// HelixReview — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// Shared data types. The Locator is the important one: every chunk we index
// carries one, and every finding the agents write has to point at one.

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum FileKind {
    Paper,
    Supplement,
    Table,
    Code,
    Doc,
    Image,
    Binary,
}

/// Exact place a piece of evidence lives. Only the fields that make sense for
/// the source are filled (page for PDFs, row/col for tables, lines for code).
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct Locator {
    pub paper_id: String,
    pub file: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub page: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub section: Option<String>,
    /// "Table 2", "Figure 1B", "Sheet S4" ...
    #[serde(skip_serializing_if = "Option::is_none")]
    pub label: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub row_start: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub row_end: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub line_start: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub line_end: Option<u32>,
}

impl Locator {
    /// Human readable form used in dossiers, e.g. `[01_Meigs | paper.pdf p.4 §Results]`
    pub fn cite(&self) -> String {
        let mut s = format!("{} | {}", self.paper_id, self.file);
        if let Some(p) = self.page {
            s.push_str(&format!(" p.{p}"));
        }
        if let Some(sec) = &self.section {
            s.push_str(&format!(" §{sec}"));
        }
        if let Some(l) = &self.label {
            s.push_str(&format!(" {l}"));
        }
        match (self.row_start, self.row_end) {
            (Some(a), Some(b)) if a != b => s.push_str(&format!(" rows {a}-{b}")),
            (Some(a), _) => s.push_str(&format!(" row {a}")),
            _ => {}
        }
        match (self.line_start, self.line_end) {
            (Some(a), Some(b)) if a != b => s.push_str(&format!(" L{a}-L{b}")),
            (Some(a), _) => s.push_str(&format!(" L{a}")),
            _ => {}
        }
        format!("[{s}]")
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Chunk {
    pub id: String,
    pub kind: String, // text | caption | table | code | figure
    pub text: String,
    pub loc: Locator,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FileRecord {
    pub path: String, // relative to the paper folder
    pub kind: FileKind,
    pub bytes: u64,
    pub sha256: String,
    #[serde(default)]
    pub description: Option<String>,
    #[serde(default)]
    pub pages: Option<u32>,
    #[serde(default)]
    pub sheets: Vec<SheetInfo>,
    #[serde(default)]
    pub images: Vec<String>,
    #[serde(default)]
    pub notes: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SheetInfo {
    pub name: String,
    pub csv: String, // normalized csv written to the derived folder
    pub rows: usize,
    pub cols: usize,
    pub columns: Vec<ColumnStats>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ColumnStats {
    pub name: String,
    pub numeric: usize,
    pub empty: usize,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub min: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub max: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub mean: Option<f64>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Inventory {
    pub paper_id: String,
    pub root: String,
    pub files: Vec<FileRecord>,
    pub sections: Vec<SectionInfo>,
    pub figures: Vec<Caption>,
    pub tables: Vec<Caption>,
    pub chunk_count: usize,
    pub ingest_ms: u128,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SectionInfo {
    pub file: String,
    pub name: String,
    pub page: u32,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Caption {
    pub file: String,
    pub label: String,
    pub page: u32,
    pub text: String,
}
