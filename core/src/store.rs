// VeriPaper — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// Small embedded vector store. No server, no extra process: a flat f32 matrix
// on disk + a metadata jsonl. For a paper (a few thousand chunks at most) a
// brute force cosine scan is ~1ms, so an ANN index would just add weight.
//
// Embeddings: by default a local hashed n-gram embedder (free, deterministic,
// offline). When Gemini embeddings are available the Python side computes
// them and pushes them in with `veripaper index-set`, which swaps the matrix.

use crate::config;
use crate::model::Chunk;
use anyhow::{bail, Result};
use serde::{Deserialize, Serialize};
use std::io::{BufRead, Write};
use std::path::{Path, PathBuf};

#[derive(Serialize, Deserialize, Clone)]
pub struct Manifest {
    pub dim: usize,
    pub count: usize,
    pub embedder: String,
}

pub struct VectorStore {
    dir: PathBuf,
    pub manifest: Manifest,
    pub chunks: Vec<Chunk>,
    vecs: Vec<f32>,
}

#[derive(Serialize)]
pub struct Hit<'a> {
    pub score: f32,
    pub cite: String,
    #[serde(flatten)]
    pub chunk: &'a Chunk,
}

impl VectorStore {
    pub fn create(dir: &Path) -> Result<Self> {
        std::fs::create_dir_all(dir)?;
        let dim = config::num("VERIPAPER_EMBED_DIM", 512usize);
        Ok(Self {
            dir: dir.to_path_buf(),
            manifest: Manifest { dim, count: 0, embedder: "hash-ngram-v1".into() },
            chunks: vec![],
            vecs: vec![],
        })
    }

    pub fn open(dir: &Path) -> Result<Self> {
        let manifest: Manifest = serde_json::from_str(&std::fs::read_to_string(dir.join("manifest.json"))?)?;
        let f = std::fs::File::open(dir.join("meta.jsonl"))?;
        let chunks: Vec<Chunk> = std::io::BufReader::new(f)
            .lines()
            .map_while(|l| l.ok())
            .filter_map(|l| serde_json::from_str(&l).ok())
            .collect();
        let raw = std::fs::read(dir.join("vectors.f32"))?;
        let vecs: Vec<f32> = raw.chunks_exact(4).map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]])).collect();
        if vecs.len() != manifest.dim * chunks.len() {
            bail!("index is corrupt: {} floats for {} chunks of dim {}", vecs.len(), chunks.len(), manifest.dim);
        }
        Ok(Self { dir: dir.to_path_buf(), manifest, chunks, vecs })
    }

    pub fn add_chunks(&mut self, chunks: &[Chunk]) -> Result<()> {
        for c in chunks {
            let v = hash_embed(&c.text, self.manifest.dim);
            self.vecs.extend_from_slice(&v);
            self.chunks.push(c.clone());
        }
        self.manifest.count = self.chunks.len();
        Ok(())
    }

    /// Replace all vectors with externally computed ones (same order as meta).
    pub fn set_vectors(&mut self, embedder: &str, rows: Vec<(String, Vec<f32>)>) -> Result<()> {
        let dim = rows.first().map(|r| r.1.len()).unwrap_or(0);
        if dim == 0 {
            bail!("no vectors given");
        }
        let pos: std::collections::HashMap<&str, usize> =
            self.chunks.iter().enumerate().map(|(i, c)| (c.id.as_str(), i)).collect();
        let mut out = vec![0f32; dim * self.chunks.len()];
        let mut seen = 0;
        for (id, mut v) in rows {
            if v.len() != dim {
                bail!("mixed vector sizes");
            }
            normalize(&mut v);
            if let Some(&i) = pos.get(id.as_str()) {
                out[i * dim..(i + 1) * dim].copy_from_slice(&v);
                seen += 1;
            }
        }
        if seen != self.chunks.len() {
            bail!("got vectors for {seen} of {} chunks", self.chunks.len());
        }
        self.vecs = out;
        self.manifest.dim = dim;
        self.manifest.embedder = embedder.to_string();
        Ok(())
    }

    pub fn save(&self) -> Result<()> {
        let mut meta = std::io::BufWriter::new(std::fs::File::create(self.dir.join("meta.jsonl"))?);
        for c in &self.chunks {
            writeln!(meta, "{}", serde_json::to_string(c)?)?;
        }
        let mut bytes = Vec::with_capacity(self.vecs.len() * 4);
        for x in &self.vecs {
            bytes.extend_from_slice(&x.to_le_bytes());
        }
        std::fs::write(self.dir.join("vectors.f32"), bytes)?;
        std::fs::write(self.dir.join("manifest.json"), serde_json::to_string_pretty(&self.manifest)?)?;
        Ok(())
    }

    /// Hybrid search: cosine on the vectors + a lexical bonus for exact terms
    /// (numbers like "0.581" or gene names matter a lot in papers and hashed
    /// embeddings blur them). `query_vec` lets Python pass a real embedding.
    pub fn search(&self, query: &str, query_vec: Option<Vec<f32>>, k: usize, file: Option<&str>) -> Vec<Hit<'_>> {
        let dim = self.manifest.dim;
        let q = match query_vec {
            Some(mut v) if v.len() == dim => {
                normalize(&mut v);
                v
            }
            _ => hash_embed(query, dim),
        };
        let terms: Vec<String> = tokens(query).into_iter().filter(|t| t.len() > 2 || t.chars().any(|c| c.is_ascii_digit())).collect();

        let mut scored: Vec<(f32, usize)> = self
            .chunks
            .iter()
            .enumerate()
            .filter(|(_, c)| file.map_or(true, |f| c.loc.file.contains(f)))
            .map(|(i, c)| {
                let v = &self.vecs[i * dim..(i + 1) * dim];
                let cos: f32 = v.iter().zip(&q).map(|(a, b)| a * b).sum();
                let low = c.text.to_lowercase();
                let hits = terms.iter().filter(|t| low.contains(t.as_str())).count();
                let lex = if terms.is_empty() { 0.0 } else { hits as f32 / terms.len() as f32 };
                (0.6 * cos + 0.4 * lex, i)
            })
            .collect();
        scored.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal));
        scored
            .into_iter()
            .take(k)
            .map(|(s, i)| Hit { score: s, cite: self.chunks[i].loc.cite(), chunk: &self.chunks[i] })
            .collect()
    }
}

pub fn tokens(s: &str) -> Vec<String> {
    s.to_lowercase()
        .split(|c: char| !(c.is_alphanumeric() || c == '.' || c == '-'))
        .map(|t| t.trim_matches(|c| c == '.' || c == '-').to_string())
        .filter(|t| !t.is_empty())
        .collect()
}

/// Feature hashing over unigrams, bigrams and char 4-grams, with the sign
/// trick so collisions cancel out instead of piling up.
pub fn hash_embed(text: &str, dim: usize) -> Vec<f32> {
    let mut v = vec![0f32; dim];
    let toks = tokens(text);
    let mut add = |s: &str, w: f32| {
        let h = fnv1a(s.as_bytes());
        let idx = (h % dim as u64) as usize;
        let sign = if (h >> 63) & 1 == 1 { -1.0 } else { 1.0 };
        v[idx] += sign * w;
    };
    for t in &toks {
        add(t, 1.0);
        let cs: Vec<char> = format!("#{t}#").chars().collect();
        for w in cs.windows(4) {
            add(&w.iter().collect::<String>(), 0.3);
        }
    }
    for w in toks.windows(2) {
        add(&format!("{} {}", w[0], w[1]), 0.7);
    }
    // sublinear tf
    for x in v.iter_mut() {
        *x = x.signum() * (1.0 + x.abs()).ln();
    }
    normalize(&mut v);
    v
}

fn normalize(v: &mut [f32]) {
    let n = v.iter().map(|x| x * x).sum::<f32>().sqrt();
    if n > 0.0 {
        v.iter_mut().for_each(|x| *x /= n);
    }
}

fn fnv1a(b: &[u8]) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
    for x in b {
        h ^= *x as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h
}
