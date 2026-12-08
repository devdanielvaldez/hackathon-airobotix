// VeriPaper — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// Ingest = read a paper folder, classify each file, segment everything into
// located chunks, write the derived artifacts and index the chunks.
//
// Layout written under <out>/:
//   inventory.json   what we found
//   chunks.jsonl     every chunk with its Locator
//   pages/           text of each pdf page (handy for agents and for the UI)
//   tables/          every sheet as a normalized csv
//   images/          embedded figures pulled out of the pdfs
//   index/           vector index (see store.rs)

pub mod pdf;
pub mod tabular;

use crate::config;
use crate::events::emit;
use crate::model::*;
use crate::store::VectorStore;
use anyhow::{Context, Result};
use rayon::prelude::*;
use serde_json::json;
use sha2::{Digest, Sha256};
use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::time::Instant;

const CODE_EXT: &[&str] = &[
    "py", "r", "ipynb", "m", "jl", "sh", "rs", "c", "cpp", "h", "java", "js", "ts", "sql", "do", "sas", "pl", "rmd", "qmd", "nf", "smk", "wdl",
];
const DOC_EXT: &[&str] = &["md", "txt", "rd", "rst", "json", "yaml", "yml", "html", "xml", "tex", "bib"];
const IMG_EXT: &[&str] = &["png", "jpg", "jpeg", "tif", "tiff", "gif", "bmp", "svg", "webp"];
const TABLE_EXT: &[&str] = &["csv", "tsv", "xlsx", "xls", "xlsm", "ods"];

pub fn classify(rel: &str) -> FileKind {
    let lower = rel.to_lowercase();
    let name = Path::new(&lower).file_name().and_then(|s| s.to_str()).unwrap_or("").to_string();
    let ext = Path::new(&lower).extension().and_then(|s| s.to_str()).unwrap_or("").to_string();
    if ext == "pdf" {
        // paper.pdf or any top-level pdf that isn't obviously a supplement
        let top = !lower.contains('/');
        let supp = lower.contains("supp") || lower.contains("correction") || lower.contains("reporting");
        return if top && !supp { FileKind::Paper } else { FileKind::Supplement };
    }
    if TABLE_EXT.contains(&ext.as_str()) {
        return FileKind::Table;
    }
    if CODE_EXT.contains(&ext.as_str()) {
        return FileKind::Code;
    }
    if DOC_EXT.contains(&ext.as_str()) || ["description", "license", "readme", "namespace"].contains(&name.as_str()) {
        return FileKind::Doc;
    }
    if IMG_EXT.contains(&ext.as_str()) {
        return FileKind::Image;
    }
    FileKind::Binary
}

pub fn list_files(root: &Path) -> Vec<PathBuf> {
    fn walk(dir: &Path, out: &mut Vec<PathBuf>) {
        let Ok(rd) = std::fs::read_dir(dir) else { return };
        for e in rd.flatten() {
            let p = e.path();
            let name = e.file_name().to_string_lossy().to_string();
            if name.starts_with('.') || name == "__MACOSX" || name == "node_modules" {
                continue;
            }
            if p.is_dir() {
                walk(&p, out)
            } else {
                out.push(p)
            }
        }
    }
    let mut v = vec![];
    walk(root, &mut v);
    v.sort();
    v
}

struct FileOut {
    rec: FileRecord,
    chunks: Vec<Chunk>,
    sections: Vec<SectionInfo>,
    captions: Vec<Caption>,
}

pub fn ingest(root: &Path, out: &Path, paper_id: Option<String>, log: Option<&Path>) -> Result<Inventory> {
    let t0 = Instant::now();
    let paper_id = paper_id.unwrap_or_else(|| root.file_name().unwrap().to_string_lossy().to_string());
    std::fs::create_dir_all(out)?;
    let log = log.map(|p| p.to_path_buf()).unwrap_or_else(|| out.join("events.jsonl"));
    emit(&log, "ingest", "start", json!({"paper_id": paper_id, "root": root}));

    // optional per-file descriptions written by the UI
    let descs: HashMap<String, String> = std::fs::read_to_string(root.join("descriptions.json"))
        .ok()
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or_default();

    let files = list_files(root);
    let chunk_chars: usize = config::num("VERIPAPER_CHUNK_CHARS", 1200);
    let overlap: usize = config::num("VERIPAPER_CHUNK_OVERLAP", 150);

    // files are independent, so do them in parallel
    let results: Vec<FileOut> = files
        .par_iter()
        .filter_map(|p| {
            let rel = p.strip_prefix(root).ok()?.to_string_lossy().replace('\\', "/");
            if rel == "descriptions.json" {
                return None;
            }
            match ingest_file(p, &rel, &paper_id, out, chunk_chars, overlap) {
                Ok(mut fo) => {
                    fo.rec.description = descs.get(&rel).cloned();
                    emit(&log, "ingest", "file", json!({"file": rel, "kind": fo.rec.kind, "chunks": fo.chunks.len()}));
                    Some(fo)
                }
                Err(e) => {
                    emit(&log, "ingest", "error", json!({"file": rel, "error": e.to_string()}));
                    None
                }
            }
        })
        .collect();

    let mut inv = Inventory {
        paper_id: paper_id.clone(),
        root: root.to_string_lossy().to_string(),
        files: vec![],
        sections: vec![],
        figures: vec![],
        tables: vec![],
        chunk_count: 0,
        ingest_ms: 0,
    };
    let mut all_chunks = vec![];
    for r in results {
        inv.files.push(r.rec);
        inv.sections.extend(r.sections);
        for c in r.captions {
            if c.label.starts_with("Table") || c.label.contains("Table") {
                inv.tables.push(c)
            } else {
                inv.figures.push(c)
            }
        }
        all_chunks.extend(r.chunks);
    }
    inv.chunk_count = all_chunks.len();

    // chunks.jsonl is the ground truth the citation verifier checks against
    let mut buf = String::new();
    for c in &all_chunks {
        buf.push_str(&serde_json::to_string(c)?);
        buf.push('\n');
    }
    std::fs::write(out.join("chunks.jsonl"), buf)?;

    let mut store = VectorStore::create(&out.join("index"))?;
    store.add_chunks(&all_chunks)?;
    store.save()?;

    inv.ingest_ms = t0.elapsed().as_millis();
    std::fs::write(out.join("inventory.json"), serde_json::to_string_pretty(&inv)?)?;
    emit(&log, "ingest", "done", json!({"paper_id": paper_id, "chunks": inv.chunk_count, "ms": inv.ingest_ms}));
    Ok(inv)
}

fn sha256_file(p: &Path) -> Result<(String, u64)> {
    let bytes = std::fs::read(p)?;
    let h = Sha256::digest(&bytes);
    Ok((hex::encode(h), bytes.len() as u64))
}

fn ingest_file(p: &Path, rel: &str, paper_id: &str, out: &Path, chunk_chars: usize, overlap: usize) -> Result<FileOut> {
    let (sha, bytes) = sha256_file(p)?;
    let kind = classify(rel);
    let mut rec = FileRecord {
        path: rel.to_string(),
        kind: kind.clone(),
        bytes,
        sha256: sha,
        description: None,
        pages: None,
        sheets: vec![],
        images: vec![],
        notes: vec![],
    };
    let mut chunks = vec![];
    let mut sections = vec![];
    let mut captions = vec![];
    let base = Locator { paper_id: paper_id.to_string(), file: rel.to_string(), ..Default::default() };

    match kind {
        FileKind::Paper | FileKind::Supplement => {
            let doc = pdf::read(p, rel, &out.join("images")).with_context(|| format!("reading {rel}"))?;
            rec.pages = Some(doc.pages.len() as u32);
            rec.images = doc.images;
            rec.notes = doc.notes;
            let pages_dir = out.join("pages");
            std::fs::create_dir_all(&pages_dir)?;
            let stem = rel.replace(['/', '.'], "_");
            for (i, txt) in doc.pages.iter().enumerate() {
                let page = i as u32 + 1;
                std::fs::write(pages_dir.join(format!("{stem}_p{page:03}.txt")), txt)?;
                let section = pdf::section_for(&doc.sections, page);
                for (k, piece) in split_text(txt, chunk_chars, overlap).into_iter().enumerate() {
                    chunks.push(Chunk {
                        id: format!("{paper_id}:{rel}:p{page}:{k}"),
                        kind: "text".into(),
                        text: piece,
                        loc: Locator { page: Some(page), section: section.clone(), ..base.clone() },
                    });
                }
            }
            for (k, c) in doc.captions.iter().enumerate() {
                chunks.push(Chunk {
                    id: format!("{paper_id}:{rel}:cap{k}"),
                    kind: "caption".into(),
                    text: format!("{}. {}", c.label, c.text),
                    loc: Locator { page: Some(c.page), label: Some(c.label.clone()), ..base.clone() },
                });
            }
            sections = doc.sections;
            captions = doc.captions;
        }
        FileKind::Table => {
            let sheets = tabular::read(p, rel, &out.join("tables"))?;
            for (info, grid) in sheets {
                let hdr = tabular::header_row(&grid);
                let header = grid.get(hdr).map(|r| r.join(" | ")).unwrap_or_default();
                // preamble rows above the header usually hold the table title
                let title: String = grid.iter().take(hdr).map(|r| r.join(" ")).collect::<Vec<_>>().join(" ");
                let label = if info.name.is_empty() { None } else { Some(format!("Sheet \"{}\"", info.name)) };
                let rows_per = 25usize;
                let body: Vec<(usize, &Vec<String>)> = grid.iter().enumerate().skip(hdr + 1).collect();
                for (k, block) in body.chunks(rows_per).enumerate() {
                    let first = block.first().map(|b| b.0 + 1).unwrap_or(1) as u32;
                    let last = block.last().map(|b| b.0 + 1).unwrap_or(1) as u32;
                    let mut text = format!("{title}\n{header}\n");
                    for (_, r) in block {
                        text.push_str(&r.join(" | "));
                        text.push('\n');
                    }
                    chunks.push(Chunk {
                        id: format!("{paper_id}:{rel}:{}:{k}", info.name),
                        kind: "table".into(),
                        text,
                        loc: Locator { label: label.clone(), row_start: Some(first), row_end: Some(last), ..base.clone() },
                    });
                }
                rec.sheets.push(info);
            }
        }
        FileKind::Code | FileKind::Doc => {
            let txt = std::fs::read_to_string(p).unwrap_or_default();
            let lines: Vec<&str> = txt.lines().collect();
            let win = 60usize;
            let mut start = 0;
            while start < lines.len() {
                let end = (start + win).min(lines.len());
                chunks.push(Chunk {
                    id: format!("{paper_id}:{rel}:L{}", start + 1),
                    kind: if kind == FileKind::Code { "code".into() } else { "text".into() },
                    text: lines[start..end].join("\n"),
                    loc: Locator { line_start: Some(start as u32 + 1), line_end: Some(end as u32), ..base.clone() },
                });
                if end == lines.len() {
                    break;
                }
                start = end - 10; // small overlap so functions aren't cut blind
            }
        }
        FileKind::Image => {
            let dir = out.join("images");
            std::fs::create_dir_all(&dir)?;
            let name = rel.replace('/', "_");
            std::fs::copy(p, dir.join(&name))?;
            rec.images.push(name);
        }
        FileKind::Binary => {
            rec.notes.push("binary file, not parsed natively — a worker can load it (e.g. .rda via R)".into());
        }
    }
    Ok(FileOut { rec, chunks, sections, captions })
}

/// Paragraph-aware splitter. Tries to cut on blank lines, then sentence ends.
pub fn split_text(txt: &str, max: usize, overlap: usize) -> Vec<String> {
    let txt = txt.trim();
    if txt.is_empty() {
        return vec![];
    }
    if txt.len() <= max {
        return vec![txt.to_string()];
    }
    let mut out = vec![];
    let chars: Vec<char> = txt.chars().collect();
    let mut start = 0;
    while start < chars.len() {
        let mut end = (start + max).min(chars.len());
        if end < chars.len() {
            // look back for a nice break point
            let window: String = chars[start..end].iter().collect();
            if let Some(i) = window.rfind("\n\n").filter(|i| *i > max / 2) {
                end = start + window[..i].chars().count();
            } else if let Some(i) = window.rfind(". ").filter(|i| *i > max / 2) {
                end = start + window[..i + 1].chars().count();
            }
        }
        out.push(chars[start..end].iter().collect::<String>().trim().to_string());
        if end >= chars.len() {
            break;
        }
        start = end.saturating_sub(overlap).max(start + 1);
    }
    out
}
