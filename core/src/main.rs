// VeriPaper — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// `veripaper` is one binary with subcommands. The Python agents call it as a
// subprocess (JSON in, JSON out) and the UI talks to `veripaper serve`.

mod browser;
mod config;
mod events;
mod ingest;
mod model;
mod sandbox;
mod server;
mod store;
mod verify;

use anyhow::Result;
use clap::{Parser, Subcommand};
use std::io::Read;
use std::path::{Path, PathBuf};

#[derive(Parser)]
#[command(name = "veripaper", version, about = "VeriPaper core — by Daniel Valdez")]
struct Cli {
    #[command(subcommand)]
    cmd: Cmd,
}

#[derive(Subcommand)]
enum Cmd {
    /// Ingest one paper folder, or a collection of them (one subfolder each)
    Ingest {
        input: PathBuf,
        /// output root; each paper goes to <out>/<paper_id>
        #[arg(long, default_value = "./workspace/derived")]
        out: PathBuf,
    },
    /// Hybrid search over a paper's index
    Search {
        /// derived folder of the paper (the one holding index/)
        paper: PathBuf,
        query: String,
        #[arg(short, default_value_t = 8)]
        k: usize,
        #[arg(long)]
        file: Option<String>,
        /// json array of floats (query embedding), optional
        #[arg(long)]
        vec: Option<String>,
    },
    /// Replace index vectors with external embeddings (jsonl on stdin: {"id","vector"})
    IndexSet {
        paper: PathBuf,
        #[arg(long)]
        embedder: String,
    },
    /// Check citations (json array on stdin: [{"id","loc","quote"}])
    Verify { paper: PathBuf },
    /// Run a worker script (json on stdin: {"lang","code","inputs"})
    Worker {
        #[arg(long, default_value = "./workspace/workers")]
        root: PathBuf,
    },
    /// Fetch a web page as text through the agent browser
    Fetch {
        url: String,
        #[arg(long, default_value = "./workspace/web_cache")]
        cache: PathBuf,
    },
    /// Keyless web search
    Websearch {
        query: String,
        #[arg(short, default_value_t = 8)]
        n: usize,
    },
    /// Start the HTTP API (+ UI if built)
    Serve,
}

/// A folder is a paper if it has a pdf at the top; otherwise each subfolder
/// that is a paper counts (hackathon collection layout).
pub fn collection_papers(root: &Path) -> Vec<PathBuf> {
    let has_pdf = |d: &Path| {
        std::fs::read_dir(d)
            .map(|rd| rd.flatten().any(|e| e.path().extension().is_some_and(|x| x.eq_ignore_ascii_case("pdf"))))
            .unwrap_or(false)
    };
    if has_pdf(root) {
        return vec![root.to_path_buf()];
    }
    let mut v: Vec<PathBuf> = std::fs::read_dir(root)
        .map(|rd| rd.flatten().map(|e| e.path()).filter(|p| p.is_dir() && has_pdf(p)).collect())
        .unwrap_or_default();
    v.sort();
    v
}

fn stdin_string() -> Result<String> {
    let mut s = String::new();
    std::io::stdin().read_to_string(&mut s)?;
    Ok(s)
}

fn main() -> Result<()> {
    config::load_dotenv();
    let cli = Cli::parse();
    match cli.cmd {
        Cmd::Ingest { input, out } => {
            let papers = collection_papers(&input);
            if papers.is_empty() {
                anyhow::bail!("no paper found in {} (expected a pdf)", input.display());
            }
            let mut res = vec![];
            for p in papers {
                let id = p.file_name().unwrap().to_string_lossy().to_string();
                let inv = ingest::ingest(&p, &out.join(&id), Some(id.clone()), None)?;
                res.push(serde_json::json!({
                    "paper_id": id, "out": out.join(&id), "files": inv.files.len(),
                    "chunks": inv.chunk_count, "ms": inv.ingest_ms
                }));
            }
            println!("{}", serde_json::to_string_pretty(&res)?);
        }
        Cmd::Search { paper, query, k, file, vec } => {
            let st = store::VectorStore::open(&paper.join("index"))?;
            let qv = vec.and_then(|s| serde_json::from_str::<Vec<f32>>(&s).ok());
            println!("{}", serde_json::to_string(&st.search(&query, qv, k, file.as_deref()))?);
        }
        Cmd::IndexSet { paper, embedder } => {
            let mut st = store::VectorStore::open(&paper.join("index"))?;
            let rows: Vec<(String, Vec<f32>)> = stdin_string()?
                .lines()
                .filter_map(|l| serde_json::from_str::<serde_json::Value>(l).ok())
                .filter_map(|v| {
                    let id = v["id"].as_str()?.to_string();
                    let vec = v["vector"].as_array()?.iter().filter_map(|x| x.as_f64()).map(|x| x as f32).collect();
                    Some((id, vec))
                })
                .collect();
            st.set_vectors(&embedder, rows)?;
            st.save()?;
            println!("{}", serde_json::to_string(&st.manifest)?);
        }
        Cmd::Verify { paper } => {
            let chunks: Vec<model::Chunk> = std::fs::read_to_string(paper.join("chunks.jsonl"))?
                .lines()
                .filter_map(|l| serde_json::from_str(l).ok())
                .collect();
            let reqs: Vec<verify::CitationReq> = serde_json::from_str(&stdin_string()?)?;
            println!("{}", serde_json::to_string(&verify::check(&chunks, reqs))?);
        }
        Cmd::Worker { root } => {
            let req: sandbox::WorkerReq = serde_json::from_str(&stdin_string()?)?;
            println!("{}", serde_json::to_string(&sandbox::run(req, &root)?)?);
        }
        Cmd::Fetch { url, cache } => {
            println!("{}", serde_json::to_string(&browser::fetch(&url, &cache)?)?);
        }
        Cmd::Websearch { query, n } => {
            println!("{}", serde_json::to_string(&browser::search(&query, n)?)?);
        }
        Cmd::Serve => {
            tokio::runtime::Runtime::new()?.block_on(server::serve())?;
        }
    }
    Ok(())
}
