// HelixReview — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// CSV / TSV / XLSX / XLS. Every sheet ends up as a plain normalized CSV in the
// derived folder so workers (pandas, R, whatever) never need excel libs.

use crate::model::{ColumnStats, SheetInfo};
use anyhow::Result;
use calamine::{open_workbook_auto, Reader};
use std::path::Path;

pub type Grid = Vec<Vec<String>>;

pub fn read(path: &Path, rel: &str, out_dir: &Path) -> Result<Vec<(SheetInfo, Grid)>> {
    let ext = path.extension().and_then(|e| e.to_str()).unwrap_or("").to_lowercase();
    let stem = rel.replace(['/', '.'], "_");
    let mut sheets = vec![];

    match ext.as_str() {
        "csv" | "tsv" | "txt" => {
            let delim = if ext == "tsv" { b'\t' } else { sniff_delim(path) };
            let mut rdr = csv::ReaderBuilder::new()
                .has_headers(false)
                .flexible(true)
                .delimiter(delim)
                .from_path(path)?;
            let grid: Grid = rdr
                .records()
                .filter_map(|r| r.ok())
                .map(|r| r.iter().map(|c| c.trim().to_string()).collect())
                .collect();
            let name = Path::new(rel).file_stem().and_then(|s| s.to_str()).unwrap_or("table").to_string();
            sheets.push(finish(name, grid, &format!("{stem}.csv"), out_dir)?);
        }
        _ => {
            let mut wb = open_workbook_auto(path)?;
            for name in wb.sheet_names().to_owned() {
                let Ok(range) = wb.worksheet_range(&name) else { continue };
                let grid: Grid = range
                    .rows()
                    .map(|r| r.iter().map(|c| c.to_string().trim().to_string()).collect())
                    .collect();
                let safe: String = name.chars().map(|c| if c.is_alphanumeric() { c } else { '_' }).collect();
                sheets.push(finish(name.clone(), grid, &format!("{stem}__{safe}.csv"), out_dir)?);
            }
        }
    }
    Ok(sheets)
}

fn finish(name: String, grid: Grid, csv_name: &str, out_dir: &Path) -> Result<(SheetInfo, Grid)> {
    std::fs::create_dir_all(out_dir)?;
    let mut w = csv::WriterBuilder::new().flexible(true).from_path(out_dir.join(csv_name))?;
    for row in &grid {
        w.write_record(row)?;
    }
    w.flush()?;

    let hdr = header_row(&grid);
    let cols = grid.iter().map(|r| r.len()).max().unwrap_or(0);
    let header: Vec<String> = (0..cols)
        .map(|i| grid.get(hdr).and_then(|r| r.get(i)).cloned().filter(|s| !s.is_empty()).unwrap_or(format!("col{}", i + 1)))
        .collect();

    let mut columns = vec![];
    for (i, h) in header.iter().enumerate() {
        let mut nums = vec![];
        let mut empty = 0;
        for r in grid.iter().skip(hdr + 1) {
            match r.get(i).map(|s| s.as_str()) {
                None | Some("") => empty += 1,
                Some(v) => {
                    if let Ok(x) = v.replace(',', "").trim_end_matches('%').parse::<f64>() {
                        nums.push(x)
                    }
                }
            }
        }
        let (min, max, mean) = if nums.is_empty() {
            (None, None, None)
        } else {
            let mn = nums.iter().cloned().fold(f64::INFINITY, f64::min);
            let mx = nums.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
            (Some(mn), Some(mx), Some(nums.iter().sum::<f64>() / nums.len() as f64))
        };
        columns.push(ColumnStats { name: h.clone(), numeric: nums.len(), empty, min, max, mean });
    }

    let info = SheetInfo { name, csv: csv_name.to_string(), rows: grid.len(), cols, columns };
    Ok((info, grid))
}

/// Supplementary sheets often start with a title line or two before the real
/// header. Pick the first row in the top 10 that is mostly filled with text.
pub fn header_row(grid: &Grid) -> usize {
    let width = grid.iter().take(20).map(|r| r.iter().filter(|c| !c.is_empty()).count()).max().unwrap_or(0);
    for (i, r) in grid.iter().take(10).enumerate() {
        let filled = r.iter().filter(|c| !c.is_empty()).count();
        let texty = r.iter().filter(|c| !c.is_empty() && c.parse::<f64>().is_err()).count();
        if width > 0 && filled * 10 >= width * 6 && texty * 2 >= filled {
            return i;
        }
    }
    0
}

fn sniff_delim(path: &Path) -> u8 {
    let head = std::fs::read_to_string(path).unwrap_or_default();
    let first = head.lines().next().unwrap_or("");
    let cands = [b',', b';', b'\t', b'|'];
    *cands.iter().max_by_key(|d| first.matches(**d as char).count()).unwrap_or(&b',')
}
