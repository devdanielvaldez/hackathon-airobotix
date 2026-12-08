// HelixReview — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// Append-only activity log (JSONL). Rust and Python both write here and the
// UI tails it over SSE, so this is the single source of "what happened".

use serde_json::{json, Value};
use std::io::Write;
use std::path::Path;

pub fn emit(log: &Path, actor: &str, kind: &str, data: Value) {
    let ev = json!({
        "ts": chrono::Utc::now().to_rfc3339(),
        "actor": actor,
        "kind": kind,
        "data": data,
    });
    if let Some(dir) = log.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    // logging must never take the pipeline down, so errors are swallowed
    if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(log) {
        let _ = writeln!(f, "{ev}");
    }
}
