// VeriPaper — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// Everything configurable comes from env vars (see .env.example). We load a
// .env file ourselves so we don't need another crate just for that.

use std::path::PathBuf;

pub fn load_dotenv() {
    // walk up from cwd looking for a .env, first one wins
    let mut dir = std::env::current_dir().ok();
    while let Some(d) = dir {
        let f = d.join(".env");
        if let Ok(txt) = std::fs::read_to_string(&f) {
            for line in txt.lines() {
                let line = line.trim();
                if line.is_empty() || line.starts_with('#') {
                    continue;
                }
                if let Some((k, v)) = line.split_once('=') {
                    let k = k.trim();
                    // strip inline comments and quotes
                    let v = v.split(" #").next().unwrap_or("").trim().trim_matches('"');
                    if std::env::var_os(k).is_none() {
                        // SAFETY: called once at startup before any threads exist
                        unsafe { std::env::set_var(k, v) };
                    }
                }
            }
            return;
        }
        dir = d.parent().map(|p| p.to_path_buf());
    }
}

pub fn var(key: &str, default: &str) -> String {
    std::env::var(key).ok().filter(|v| !v.is_empty()).unwrap_or_else(|| default.to_string())
}

pub fn num<T: std::str::FromStr>(key: &str, default: T) -> T {
    std::env::var(key).ok().and_then(|v| v.parse().ok()).unwrap_or(default)
}

pub fn workspace() -> PathBuf {
    PathBuf::from(var("VERIPAPER_WORKSPACE", "./workspace"))
}
