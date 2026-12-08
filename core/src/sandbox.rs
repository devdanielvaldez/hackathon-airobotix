// VeriPaper — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// Workers: little scripts the agents write (recompute a p-value, refit a
// model, re-plot a figure...). Each one runs in its own folder with a clean
// env, cpu + wall clock limits and capped output. Everything it touches stays
// in that folder so the run is fully auditable afterwards.
//
// NOTE: natively this is process-level isolation only. For untrusted code use
// the docker image (network off, read-only inputs) — see README.

use crate::config;
use anyhow::{bail, Result};
use serde::{Deserialize, Serialize};
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

#[derive(Deserialize)]
pub struct WorkerReq {
    #[serde(default)]
    pub id: Option<String>,
    pub lang: String, // python | r | sh
    pub code: String,
    /// files the script may read; they get symlinked into ./inputs
    #[serde(default)]
    pub inputs: Vec<String>,
    #[serde(default)]
    pub timeout_secs: Option<u64>,
    #[serde(default)]
    pub purpose: Option<String>,
}

#[derive(Serialize)]
pub struct WorkerRes {
    pub id: String,
    pub dir: String,
    pub exit_code: Option<i32>,
    pub timed_out: bool,
    pub ms: u128,
    pub stdout: String,
    pub stderr: String,
    pub files: Vec<String>,
}

pub fn run(req: WorkerReq, root: &Path) -> Result<WorkerRes> {
    let id = req.id.clone().unwrap_or_else(|| format!("w_{}", &uuid::Uuid::new_v4().simple().to_string()[..10]));
    if id.contains('/') || id.contains("..") {
        bail!("bad worker id");
    }
    let dir = root.join(&id);
    let inputs = dir.join("inputs");
    std::fs::create_dir_all(&inputs)?;

    for p in &req.inputs {
        let src = PathBuf::from(p);
        if let Some(name) = src.file_name() {
            let dst = inputs.join(name);
            if !dst.exists() {
                let abs = std::fs::canonicalize(&src)?;
                #[cfg(unix)]
                std::os::unix::fs::symlink(&abs, &dst)?;
                #[cfg(not(unix))]
                std::fs::copy(&abs, &dst)?;
            }
        }
    }

    let (file, interp) = match req.lang.as_str() {
        "python" | "py" => ("main.py", config::var("VERIPAPER_WORKER_PYTHON", "python3")),
        "r" | "R" => ("main.R", config::var("VERIPAPER_WORKER_RSCRIPT", "Rscript")),
        "sh" | "bash" => ("main.sh", "sh".to_string()),
        other => bail!("unsupported worker language: {other}"),
    };
    std::fs::write(dir.join(file), &req.code)?;
    if let Some(p) = &req.purpose {
        std::fs::write(dir.join("PURPOSE.txt"), p)?;
    }

    let timeout = req.timeout_secs.unwrap_or(config::num("VERIPAPER_WORKER_TIMEOUT_SECS", 90));
    let cpu = config::num("VERIPAPER_WORKER_CPU_SECS", 60u64);
    let max_out = config::num("VERIPAPER_WORKER_MAX_OUTPUT_KB", 512usize) * 1024;

    let t0 = Instant::now();
    let mut child = Command::new("sh")
        .arg("-c")
        .arg(format!("ulimit -t {cpu} 2>/dev/null; exec \"$0\" {file}"))
        .arg(&interp)
        .current_dir(&dir)
        .env_clear()
        .env("PATH", std::env::var("PATH").unwrap_or_default())
        .env("HOME", &dir)
        .env("MPLBACKEND", "Agg")
        .env("PYTHONDONTWRITEBYTECODE", "1")
        .env("PYTHONHASHSEED", "0")
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;

    // drain pipes on threads so a chatty script can't deadlock us
    let mut so = child.stdout.take().unwrap();
    let mut se = child.stderr.take().unwrap();
    let ho = std::thread::spawn(move || {
        let mut b = vec![];
        let _ = so.read_to_end(&mut b);
        b
    });
    let he = std::thread::spawn(move || {
        let mut b = vec![];
        let _ = se.read_to_end(&mut b);
        b
    });

    let mut timed_out = false;
    let status = loop {
        if let Some(st) = child.try_wait()? {
            break Some(st);
        }
        if t0.elapsed() > Duration::from_secs(timeout) {
            let _ = child.kill();
            timed_out = true;
            break child.wait().ok();
        }
        std::thread::sleep(Duration::from_millis(25));
    };

    let cut = |b: Vec<u8>| {
        let mut s = String::from_utf8_lossy(&b).to_string();
        if s.len() > max_out {
            let mut end = max_out;
            while !s.is_char_boundary(end) {
                end -= 1;
            }
            s.truncate(end);
            s.push_str("\n…[output truncated]");
        }
        s
    };
    let stdout = cut(ho.join().unwrap_or_default());
    let stderr = cut(he.join().unwrap_or_default());
    std::fs::write(dir.join("stdout.txt"), &stdout)?;
    std::fs::write(dir.join("stderr.txt"), &stderr)?;

    let mut files: Vec<String> = std::fs::read_dir(&dir)?
        .flatten()
        .map(|e| e.file_name().to_string_lossy().to_string())
        .filter(|n| n != "inputs")
        .collect();
    files.sort();

    let res = WorkerRes {
        id,
        dir: dir.to_string_lossy().to_string(),
        exit_code: status.and_then(|s| s.code()),
        timed_out,
        ms: t0.elapsed().as_millis(),
        stdout,
        stderr,
        files,
    };
    std::fs::write(dir.join("result.json"), serde_json::to_string_pretty(&res)?)?;
    Ok(res)
}
