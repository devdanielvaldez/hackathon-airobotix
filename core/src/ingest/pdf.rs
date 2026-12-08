// HelixReview — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// PDF reading. We keep text per page (page numbers are what reviewers cite),
// guess the section headers, pull figure/table captions and dump embedded
// images so the vision agent can look at them later.

use crate::model::{Caption, SectionInfo};
use anyhow::Result;
use once_cell::sync::Lazy;
use regex::Regex;
use std::path::Path;

pub struct PdfDoc {
    pub pages: Vec<String>,
    pub sections: Vec<SectionInfo>,
    pub captions: Vec<Caption>,
    pub images: Vec<String>,
    pub notes: Vec<String>,
}

// Common headers across journals. Anchored to a line so we don't match words
// in the middle of a paragraph.
static SECTION_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"(?im)^\s*(?:\d{1,2}\.?\s+)?(abstract|summary|introduction|background|methods?|materials and methods|patients and methods|experimental procedures|results(?: and discussion)?|discussion|conclusions?|limitations|references|acknowledg(?:e)?ments|supplementary (?:materials?|information)|online methods)\s*$").unwrap()
});

static CAPTION_RE: Lazy<Regex> = Lazy::new(|| {
    Regex::new(r"(?m)^\s*((?:Fig(?:ure)?|Table|Extended Data Fig(?:ure)?|Supplementary (?:Fig(?:ure)?|Table))\.?\s*S?\d+[A-Za-z]?)[\.:\s|—-]+(.{10,400})").unwrap()
});

pub fn read(path: &Path, rel: &str, img_dir: &Path) -> Result<PdfDoc> {
    let bytes = std::fs::read(path)?;
    let mut notes = vec![];

    let pages = match pdf_extract::extract_text_from_mem_by_pages(&bytes) {
        Ok(p) => p,
        Err(e) => {
            // some scanned / odd PDFs blow up the extractor; fall back to lopdf
            notes.push(format!("pdf-extract failed ({e}), used lopdf fallback"));
            fallback_pages(&bytes).unwrap_or_default()
        }
    };
    let pages: Vec<String> = pages.into_iter().map(|p| clean(&p)).collect();

    if pages.iter().all(|p| p.trim().len() < 40) {
        notes.push("no text layer found — probably a scan, needs OCR/vision".into());
    }

    let mut sections = vec![];
    let mut captions = vec![];
    for (i, txt) in pages.iter().enumerate() {
        let page = i as u32 + 1;
        for m in SECTION_RE.captures_iter(txt) {
            let name = title_case(m.get(1).unwrap().as_str());
            // keep every occurrence: structured abstracts repeat the headers on
            // page 1, the body ones later win in section_for()
            if sections.last().map_or(true, |s: &SectionInfo| s.name != name || s.page != page) {
                sections.push(SectionInfo { file: rel.to_string(), name, page });
            }
        }
        for m in CAPTION_RE.captures_iter(txt) {
            let label = normalize_label(m.get(1).unwrap().as_str());
            let text = m.get(2).unwrap().as_str().trim().to_string();
            captions.push(Caption { file: rel.to_string(), label, page, text });
        }
    }

    let images = extract_images(&bytes, rel, img_dir).unwrap_or_else(|e| {
        notes.push(format!("image extraction failed: {e}"));
        vec![]
    });

    Ok(PdfDoc { pages, sections, captions, images, notes })
}

/// Which section a given page/offset falls under, based on what we detected.
pub fn section_for(sections: &[SectionInfo], page: u32) -> Option<String> {
    sections.iter().filter(|s| s.page <= page).last().map(|s| s.name.clone())
}

fn fallback_pages(bytes: &[u8]) -> Result<Vec<String>> {
    let doc = lopdf::Document::load_mem(bytes)?;
    let mut out = vec![];
    for (n, _) in doc.get_pages() {
        out.push(doc.extract_text(&[n]).unwrap_or_default());
    }
    Ok(out)
}

fn extract_images(bytes: &[u8], rel: &str, img_dir: &Path) -> Result<Vec<String>> {
    let doc = lopdf::Document::load_mem(bytes)?;
    let stem = rel.replace(['/', '.'], "_");
    let mut saved = vec![];
    for (page_no, page_id) in doc.get_pages() {
        let Ok(imgs) = doc.get_page_images(page_id) else { continue };
        for (k, img) in imgs.iter().enumerate() {
            // skip tiny stuff (logos, bullets, icons)
            if img.width < 120 || img.height < 120 {
                continue;
            }
            let filters = img.filters.clone().unwrap_or_default();
            let ext = if filters.iter().any(|f| f == "DCTDecode") {
                "jpg"
            } else if filters.iter().any(|f| f == "JPXDecode") {
                "jp2"
            } else {
                // raw/flate pixel data, we keep it but it needs decoding downstream
                "raw"
            };
            std::fs::create_dir_all(img_dir)?;
            let name = format!("{stem}_p{page_no}_img{}.{ext}", k + 1);
            std::fs::write(img_dir.join(&name), img.content)?;
            saved.push(name);
        }
    }
    Ok(saved)
}

fn clean(s: &str) -> String {
    // join hyphenated line breaks ("signifi-\ncant") and squash blank runs
    let s = s.replace("-\n", "");
    let mut out = String::with_capacity(s.len());
    let mut blank = 0;
    for line in s.lines() {
        if line.trim().is_empty() {
            blank += 1;
            if blank > 1 {
                continue;
            }
        } else {
            blank = 0;
        }
        out.push_str(line.trim_end());
        out.push('\n');
    }
    out
}

fn title_case(s: &str) -> String {
    let s = s.to_lowercase();
    let mut c = s.chars();
    match c.next() {
        Some(f) => f.to_uppercase().collect::<String>() + c.as_str(),
        None => s,
    }
}

fn normalize_label(s: &str) -> String {
    let s = s.replace("Fig.", "Figure").replace("Fig ", "Figure ");
    let re = Regex::new(r"\s+").unwrap();
    re.replace_all(s.trim(), " ").to_string()
}
