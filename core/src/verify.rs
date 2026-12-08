// HelixReview — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// Citation checker. Every finding an agent writes comes with a locator and a
// short verbatim quote. Here we confirm the quote really is at that location.
// If it's somewhere else in the paper we hand back the right locator; if it is
// nowhere, the finding gets flagged and the dossier writer drops it.
// A made-up citation scores zero in the judging, so this is not optional.

use crate::model::{Chunk, Locator};
use serde::{Deserialize, Serialize};
use std::collections::HashSet;

#[derive(Deserialize)]
pub struct CitationReq {
    pub id: String,
    pub loc: Locator,
    pub quote: String,
}

#[derive(Serialize)]
pub struct CitationRes {
    pub id: String,
    /// exact | fuzzy | moved | not_found
    pub status: String,
    pub score: f32,
    pub cite: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub corrected: Option<Locator>,
}

fn norm(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut sp = false;
    for c in s.chars() {
        if c.is_alphanumeric() || c == '.' || c == '%' {
            out.extend(c.to_lowercase());
            sp = false;
        } else if !sp {
            out.push(' ');
            sp = true;
        }
    }
    out.trim().to_string()
}

fn coverage(quote: &str, text: &str) -> f32 {
    let nq = norm(quote);
    let nt = norm(text);
    if nq.is_empty() {
        return 0.0;
    }
    if nt.contains(&nq) {
        return 1.0;
    }
    let tset: HashSet<&str> = nt.split(' ').collect();
    let q: Vec<&str> = nq.split(' ').collect();
    q.iter().filter(|w| tset.contains(*w)).count() as f32 / q.len() as f32
}

fn loc_matches(want: &Locator, have: &Locator) -> bool {
    if !have.file.ends_with(&want.file) && !want.file.ends_with(&have.file) {
        return false;
    }
    if let (Some(a), Some(b)) = (want.page, have.page) {
        if a != b {
            return false;
        }
    }
    if let Some(r) = want.row_start {
        let (s, e) = (have.row_start.unwrap_or(0), have.row_end.unwrap_or(u32::MAX));
        if r < s || r > e {
            return false;
        }
    }
    if let Some(l) = want.line_start {
        let (s, e) = (have.line_start.unwrap_or(0), have.line_end.unwrap_or(u32::MAX));
        if l < s || l > e {
            return false;
        }
    }
    true
}

pub fn check(chunks: &[Chunk], reqs: Vec<CitationReq>) -> Vec<CitationRes> {
    reqs.into_iter()
        .map(|r| {
            let at_loc = chunks
                .iter()
                .filter(|c| loc_matches(&r.loc, &c.loc))
                .map(|c| coverage(&r.quote, &c.text))
                .fold(0.0f32, f32::max);
            if at_loc >= 0.999 {
                return CitationRes { id: r.id, status: "exact".into(), score: at_loc, cite: r.loc.cite(), corrected: None };
            }
            if at_loc >= 0.85 {
                return CitationRes { id: r.id, status: "fuzzy".into(), score: at_loc, cite: r.loc.cite(), corrected: None };
            }
            // not where they said — look everywhere
            let best = chunks
                .iter()
                .map(|c| (coverage(&r.quote, &c.text), c))
                .max_by(|a, b| a.0.partial_cmp(&b.0).unwrap_or(std::cmp::Ordering::Equal));
            match best {
                Some((s, c)) if s >= 0.85 => CitationRes {
                    id: r.id,
                    status: "moved".into(),
                    score: s,
                    cite: c.loc.cite(),
                    corrected: Some(c.loc.clone()),
                },
                _ => CitationRes { id: r.id, status: "not_found".into(), score: at_loc, cite: r.loc.cite(), corrected: None },
            }
        })
        .collect()
}
