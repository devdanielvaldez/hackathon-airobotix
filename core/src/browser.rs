// VeriPaper — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// The agents' own browser. Plain HTTP + HTML→text, no Chrome, no JS engine.
// Every page is cached on disk (keyed by url hash) and every fetch is logged,
// so web evidence is citable by url + cache file and runs are repeatable.

use crate::config;
use anyhow::{bail, Result};
use once_cell::sync::Lazy;
use regex::Regex;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::path::Path;
use std::sync::Mutex;
use std::time::{Duration, Instant};

#[derive(Serialize, serde::Deserialize)]
pub struct Page {
    pub url: String,
    pub final_url: String,
    pub status: u16,
    pub content_type: String,
    pub title: Option<String>,
    pub text: String,
    pub links: Vec<String>,
    pub cached: bool,
    pub cache_file: String,
}

#[derive(Serialize)]
pub struct SearchResult {
    pub title: String,
    pub url: String,
    pub snippet: String,
}

static LAST: Lazy<Mutex<Option<Instant>>> = Lazy::new(|| Mutex::new(None));

fn client() -> Result<reqwest::blocking::Client> {
    Ok(reqwest::blocking::Client::builder()
        .user_agent(config::var("VERIPAPER_WEB_USER_AGENT", "VeriPaper/0.1"))
        .timeout(Duration::from_secs(config::num("VERIPAPER_WEB_TIMEOUT_SECS", 20)))
        .redirect(reqwest::redirect::Policy::limited(6))
        .build()?)
}

// be polite: one request every VERIPAPER_WEB_RATE_MS per process
fn throttle() {
    let gap = Duration::from_millis(config::num("VERIPAPER_WEB_RATE_MS", 350));
    let mut last = LAST.lock().unwrap();
    if let Some(t) = *last {
        let el = t.elapsed();
        if el < gap {
            std::thread::sleep(gap - el);
        }
    }
    *last = Some(Instant::now());
}

pub fn fetch(url: &str, cache_dir: &Path) -> Result<Page> {
    if !(url.starts_with("http://") || url.starts_with("https://")) {
        bail!("only http(s) urls");
    }
    let key = hex::encode(Sha256::digest(url.as_bytes()));
    let cache_file = cache_dir.join(format!("{}.json", &key[..24]));
    if let Ok(s) = std::fs::read_to_string(&cache_file) {
        if let Ok(mut p) = serde_json::from_str::<Page>(&s) {
            p.cached = true;
            return Ok(p);
        }
    }

    throttle();
    let resp = client()?.get(url).send()?;
    let status = resp.status().as_u16();
    let final_url = resp.url().to_string();
    let ctype = resp.headers().get("content-type").and_then(|v| v.to_str().ok()).unwrap_or("").to_string();
    let max = config::num("VERIPAPER_WEB_MAX_PAGE_KB", 800usize) * 1024;
    let bytes = resp.bytes()?;
    let bytes = &bytes[..bytes.len().min(max)];

    let (title, text, links) = if ctype.contains("html") {
        let html = String::from_utf8_lossy(bytes);
        let title = TITLE_RE.captures(&html).map(|c| html_unescape(c[1].trim()));
        let links = LINK_RE
            .captures_iter(&html)
            .map(|c| c[1].to_string())
            .filter(|l| l.starts_with("http"))
            .take(80)
            .collect();
        let text = html2text::from_read(bytes, 110).unwrap_or_default();
        (title, text, links)
    } else if ctype.contains("pdf") {
        let pdf_path = cache_dir.join(format!("{}.pdf", &key[..24]));
        std::fs::create_dir_all(cache_dir)?;
        std::fs::write(&pdf_path, bytes)?;
        let text = pdf_extract::extract_text_from_mem(bytes).unwrap_or_default();
        (None, text, vec![])
    } else {
        (None, String::from_utf8_lossy(bytes).to_string(), vec![])
    };

    let page = Page {
        url: url.to_string(),
        final_url,
        status,
        content_type: ctype,
        title,
        text,
        links,
        cached: false,
        cache_file: cache_file.to_string_lossy().to_string(),
    };
    std::fs::create_dir_all(cache_dir)?;
    std::fs::write(&cache_file, serde_json::to_string(&page)?)?;
    Ok(page)
}

/// Keyless web search through DuckDuckGo's html endpoint. Scientific lookups
/// should go through PubMed/OpenAlex first; this is the general fallback.
pub fn search(q: &str, max: usize) -> Result<Vec<SearchResult>> {
    throttle();
    let html = client()?.get("https://html.duckduckgo.com/html/").query(&[("q", q)]).send()?.text()?;
    let mut out = vec![];
    for c in RESULT_RE.captures_iter(&html) {
        let mut url = html_unescape(&c[1]);
        // ddg wraps links in a redirect: //duckduckgo.com/l/?uddg=<encoded>
        if let Some(i) = url.find("uddg=") {
            let enc = url[i + 5..].split('&').next().unwrap_or("");
            url = percent_decode(enc);
        }
        let title = strip_tags(&c[2]);
        let snippet = strip_tags(c.get(3).map(|m| m.as_str()).unwrap_or(""));
        out.push(SearchResult { title, url, snippet });
        if out.len() >= max {
            break;
        }
    }
    Ok(out)
}

static TITLE_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"(?is)<title[^>]*>(.*?)</title>").unwrap());
static LINK_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r##"(?i)<a[^>]+href="([^"#]+)""##).unwrap());
static RESULT_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r#"(?s)<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?(?:class="result__snippet"[^>]*>(.*?)</a>)?"#).unwrap()
});
static TAG_RE: Lazy<Regex> = Lazy::new(|| Regex::new(r"<[^>]+>").unwrap());

fn strip_tags(s: &str) -> String {
    html_unescape(TAG_RE.replace_all(s, "").trim())
}

fn html_unescape(s: &str) -> String {
    s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", "\"").replace("&#x27;", "'").replace("&#39;", "'")
}

fn percent_decode(s: &str) -> String {
    let b = s.as_bytes();
    let mut out = vec![];
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'%' && i + 2 < b.len() {
            if let Ok(v) = u8::from_str_radix(&s[i + 1..i + 3], 16) {
                out.push(v);
                i += 3;
                continue;
            }
        }
        out.push(if b[i] == b'+' { b' ' } else { b[i] });
        i += 1;
    }
    String::from_utf8_lossy(&out).to_string()
}
