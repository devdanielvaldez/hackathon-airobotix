// VeriPaper — core engine
// Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
//
// HTTP API for the web UI. Projects live on disk under the workspace:
//
//   workspace/projects/<id>/project.json      name, description, instructions
//   workspace/projects/<id>/files/<paper>/    what the user uploaded
//   workspace/projects/<id>/derived/<paper>/  ingest output (chunks, index…)
//   workspace/projects/<id>/runs/             agent runs, workers, dossiers
//   workspace/projects/<id>/events.jsonl      activity log (streamed via SSE)

use crate::{browser, config, events::emit, ingest, sandbox, store::VectorStore};
use axum::{
    extract::{DefaultBodyLimit, Multipart, Path as AxPath, Query},
    http::{header, StatusCode},
    response::{
        sse::{Event, KeepAlive, Sse},
        IntoResponse, Response,
    },
    routing::{get, post},
    Json, Router,
};
use serde::Deserialize;
use serde_json::{json, Value};
use std::convert::Infallible;
use std::path::{Path, PathBuf};
use std::time::Duration;
use tokio_stream::Stream;
use tower_http::cors::CorsLayer;
use tower_http::services::{ServeDir, ServeFile};

type ApiResult = Result<Json<Value>, (StatusCode, String)>;

fn err<E: std::fmt::Display>(e: E) -> (StatusCode, String) {
    (StatusCode::BAD_REQUEST, e.to_string())
}

fn projects_root() -> PathBuf {
    config::workspace().join("projects")
}

fn project_dir(id: &str) -> Result<PathBuf, (StatusCode, String)> {
    if id.is_empty() || id.contains('/') || id.contains("..") {
        return Err(err("bad project id"));
    }
    let d = projects_root().join(id);
    if !d.join("project.json").exists() {
        return Err((StatusCode::NOT_FOUND, "project not found".into()));
    }
    Ok(d)
}

/// Resolve a user supplied relative path inside `base`, refusing escapes.
fn inside(base: &Path, rel: &str) -> Result<PathBuf, (StatusCode, String)> {
    if rel.split('/').any(|p| p == "..") || rel.starts_with('/') {
        return Err(err("path escapes project"));
    }
    Ok(base.join(rel))
}

fn safe_name(s: &str) -> String {
    let s: String = s.chars().map(|c| if c.is_alphanumeric() || "-_.".contains(c) { c } else { '_' }).collect();
    s.trim_matches('.').to_string()
}

pub async fn serve() -> anyhow::Result<()> {
    std::fs::create_dir_all(projects_root())?;
    let mut app = Router::new()
        .route("/api/health", get(|| async { Json(json!({"ok": true, "name": "veripaper", "author": "Daniel Valdez"})) }))
        .route("/api/projects", get(list_projects).post(create_project))
        .route("/api/projects/{id}", get(get_project).patch(update_project))
        .route("/api/projects/{id}/upload", post(upload))
        .route("/api/projects/{id}/import", post(import_folder))
        .route("/api/projects/{id}/describe", post(describe_file))
        .route("/api/projects/{id}/files", get(list_files))
        .route("/api/projects/{id}/file", get(read_file))
        .route("/api/projects/{id}/ingest", post(run_ingest))
        .route("/api/projects/{id}/run", post(run_agents))
        .route("/api/projects/{id}/events", get(events))
        .route("/api/projects/{id}/search", get(search))
        .route("/api/projects/{id}/worker", post(worker))
        .route("/api/llm/status", get(llm_status))
        .route("/api/web/fetch", post(web_fetch))
        .route("/api/web/search", post(web_search))
        .layer(DefaultBodyLimit::max(512 * 1024 * 1024))
        .layer(CorsLayer::permissive());

    // serve the built UI if it's there
    let dist = PathBuf::from(config::var("VERIPAPER_UI_DIST", "./web/dist"));
    if dist.join("index.html").exists() {
        app = app.fallback_service(ServeDir::new(&dist).fallback(ServeFile::new(dist.join("index.html"))));
    }

    let addr = format!("{}:{}", config::var("VERIPAPER_HOST", "127.0.0.1"), config::var("VERIPAPER_PORT", "8787"));
    println!("veripaper api listening on http://{addr}");
    let listener = tokio::net::TcpListener::bind(&addr).await?;
    axum::serve(listener, app).await?;
    Ok(())
}

async fn list_projects() -> ApiResult {
    let mut out = vec![];
    if let Ok(rd) = std::fs::read_dir(projects_root()) {
        for e in rd.flatten() {
            if let Ok(s) = std::fs::read_to_string(e.path().join("project.json")) {
                if let Ok(v) = serde_json::from_str::<Value>(&s) {
                    out.push(v);
                }
            }
        }
    }
    out.sort_by(|a, b| b["created"].as_str().cmp(&a["created"].as_str()));
    Ok(Json(json!(out)))
}

#[derive(Deserialize)]
struct NewProject {
    name: String,
    #[serde(default)]
    description: String,
    #[serde(default)]
    instructions: String,
}

async fn create_project(Json(p): Json<NewProject>) -> ApiResult {
    let id = format!("{}-{}", safe_name(&p.name.to_lowercase()).chars().take(32).collect::<String>(), &uuid::Uuid::new_v4().simple().to_string()[..6]);
    let dir = projects_root().join(&id);
    for sub in ["files", "derived", "runs"] {
        std::fs::create_dir_all(dir.join(sub)).map_err(err)?;
    }
    let v = json!({
        "id": id, "name": p.name, "description": p.description, "instructions": p.instructions,
        "created": chrono::Utc::now().to_rfc3339(), "status": "draft",
    });
    std::fs::write(dir.join("project.json"), serde_json::to_string_pretty(&v).unwrap()).map_err(err)?;
    emit(&dir.join("events.jsonl"), "user", "project.created", json!({"name": v["name"]}));
    Ok(Json(v))
}

async fn get_project(AxPath(id): AxPath<String>) -> ApiResult {
    let d = project_dir(&id)?;
    let mut v: Value = serde_json::from_str(&std::fs::read_to_string(d.join("project.json")).map_err(err)?).map_err(err)?;
    // attach paper inventories when ingested
    let mut papers = vec![];
    if let Ok(rd) = std::fs::read_dir(d.join("files")) {
        for e in rd.flatten().filter(|e| e.path().is_dir()) {
            let name = e.file_name().to_string_lossy().to_string();
            let inv = std::fs::read_to_string(d.join("derived").join(&name).join("inventory.json"))
                .ok()
                .and_then(|s| serde_json::from_str::<Value>(&s).ok());
            let dossier = d.join("runs").join(&name).join("dossier.json").exists();
            papers.push(json!({"paper_id": name, "ingested": inv.is_some(), "inventory": inv, "dossier": dossier}));
        }
    }
    v["papers"] = json!(papers);
    Ok(Json(v))
}

async fn update_project(AxPath(id): AxPath<String>, Json(patch): Json<Value>) -> ApiResult {
    let d = project_dir(&id)?;
    let f = d.join("project.json");
    let mut v: Value = serde_json::from_str(&std::fs::read_to_string(&f).map_err(err)?).map_err(err)?;
    for k in ["name", "description", "instructions"] {
        if let Some(x) = patch.get(k) {
            v[k] = x.clone();
        }
    }
    std::fs::write(&f, serde_json::to_string_pretty(&v).unwrap()).map_err(err)?;
    Ok(Json(v))
}

/// multipart fields: paper (folder name, optional), description (optional),
/// subdir (data | supplements | code, optional), then one or more `file`s.
async fn upload(AxPath(id): AxPath<String>, mut mp: Multipart) -> ApiResult {
    let d = project_dir(&id)?;
    let mut paper = "paper_1".to_string();
    let mut desc: Option<String> = None;
    let mut subdir = String::new();
    let mut saved = vec![];
    while let Some(field) = mp.next_field().await.map_err(err)? {
        match field.name().unwrap_or("") {
            "paper" => paper = safe_name(&field.text().await.map_err(err)?),
            "description" => desc = Some(field.text().await.map_err(err)?).filter(|s| !s.is_empty()),
            "subdir" => subdir = safe_name(&field.text().await.map_err(err)?),
            "file" => {
                let name = safe_name(field.file_name().unwrap_or("upload.bin"));
                let bytes = field.bytes().await.map_err(err)?;
                let rel = if subdir.is_empty() { name.clone() } else { format!("{subdir}/{name}") };
                let dst = d.join("files").join(&paper).join(&rel);
                std::fs::create_dir_all(dst.parent().unwrap()).map_err(err)?;
                std::fs::write(&dst, &bytes).map_err(err)?;
                if let Some(ds) = &desc {
                    set_description(&d.join("files").join(&paper), &rel, ds).map_err(err)?;
                }
                emit(&d.join("events.jsonl"), "user", "file.uploaded", json!({"paper": paper, "file": rel, "bytes": bytes.len()}));
                saved.push(rel);
            }
            _ => {}
        }
    }
    Ok(Json(json!({"paper": paper, "saved": saved})))
}

fn set_description(paper_dir: &Path, rel: &str, desc: &str) -> anyhow::Result<()> {
    let f = paper_dir.join("descriptions.json");
    let mut m: serde_json::Map<String, Value> =
        std::fs::read_to_string(&f).ok().and_then(|s| serde_json::from_str(&s).ok()).unwrap_or_default();
    m.insert(rel.to_string(), json!(desc));
    std::fs::write(f, serde_json::to_string_pretty(&m)?)?;
    Ok(())
}

#[derive(Deserialize)]
struct Describe {
    paper: String,
    file: String,
    description: String,
}

async fn describe_file(AxPath(id): AxPath<String>, Json(b): Json<Describe>) -> ApiResult {
    let d = project_dir(&id)?;
    let pd = inside(&d.join("files"), &b.paper)?;
    set_description(&pd, &b.file, &b.description).map_err(err)?;
    Ok(Json(json!({"ok": true})))
}

#[derive(Deserialize)]
struct Import {
    path: String,
}

/// Copy a local collection folder (hackathon layout: one subfolder per paper,
/// or a single paper folder) into the project.
async fn import_folder(AxPath(id): AxPath<String>, Json(b): Json<Import>) -> ApiResult {
    let d = project_dir(&id)?;
    let src = PathBuf::from(&b.path);
    if !src.is_dir() {
        return Err(err("not a folder"));
    }
    let papers = crate::collection_papers(&src);
    let mut out = vec![];
    for p in papers {
        let name = p.file_name().unwrap().to_string_lossy().to_string();
        let dst = d.join("files").join(&name);
        for f in ingest::list_files(&p) {
            let rel = f.strip_prefix(&p).unwrap();
            let t = dst.join(rel);
            std::fs::create_dir_all(t.parent().unwrap()).map_err(err)?;
            std::fs::copy(&f, &t).map_err(err)?;
        }
        out.push(name);
    }
    emit(&d.join("events.jsonl"), "user", "collection.imported", json!({"from": b.path, "papers": out}));
    Ok(Json(json!({"papers": out})))
}

async fn list_files(AxPath(id): AxPath<String>) -> ApiResult {
    let d = project_dir(&id)?;
    let files: Vec<Value> = ingest::list_files(&d)
        .into_iter()
        .filter_map(|p| {
            let rel = p.strip_prefix(&d).ok()?.to_string_lossy().to_string();
            // index internals are noise for the explorer
            if rel.contains("/index/") {
                return None;
            }
            let md = std::fs::metadata(&p).ok()?;
            Some(json!({"path": rel, "bytes": md.len()}))
        })
        .collect();
    Ok(Json(json!(files)))
}

#[derive(Deserialize)]
struct FileQ {
    path: String,
}

async fn read_file(AxPath(id): AxPath<String>, Query(q): Query<FileQ>) -> Result<Response, (StatusCode, String)> {
    let d = project_dir(&id)?;
    let p = inside(&d, &q.path)?;
    let bytes = std::fs::read(&p).map_err(|e| (StatusCode::NOT_FOUND, e.to_string()))?;
    let ext = p.extension().and_then(|e| e.to_str()).unwrap_or("").to_lowercase();
    let ctype = match ext.as_str() {
        "pdf" => "application/pdf",
        "json" => "application/json",
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "svg" => "image/svg+xml",
        "html" => "text/plain; charset=utf-8", // never render agent html inline
        "csv" | "md" | "txt" | "py" | "r" | "jsonl" | "log" => "text/plain; charset=utf-8",
        _ => "application/octet-stream",
    };
    Ok(([(header::CONTENT_TYPE, ctype)], bytes).into_response())
}

async fn run_ingest(AxPath(id): AxPath<String>) -> ApiResult {
    let d = project_dir(&id)?;
    let res = tokio::task::spawn_blocking(move || {
        let log = d.join("events.jsonl");
        let mut out = vec![];
        if let Ok(rd) = std::fs::read_dir(d.join("files")) {
            for e in rd.flatten().filter(|e| e.path().is_dir()) {
                let name = e.file_name().to_string_lossy().to_string();
                match ingest::ingest(&e.path(), &d.join("derived").join(&name), Some(name.clone()), Some(&log)) {
                    Ok(inv) => out.push(json!({"paper_id": name, "chunks": inv.chunk_count, "files": inv.files.len(), "ms": inv.ingest_ms})),
                    Err(e) => out.push(json!({"paper_id": name, "error": e.to_string()})),
                }
            }
        }
        out
    })
    .await
    .map_err(err)?;
    Ok(Json(json!(res)))
}

/// Kick off the Python orchestrator for the whole project in the background.
async fn run_agents(AxPath(id): AxPath<String>) -> ApiResult {
    let d = project_dir(&id)?;
    let py = config::var("VERIPAPER_PYTHON", "python3");
    let agents_dir = std::fs::canonicalize(config::var("VERIPAPER_AGENTS_DIR", "./agents")).map_err(err)?;
    let log = std::fs::File::create(d.join("runs").join("orchestrator.log")).map_err(err)?;
    let child = std::process::Command::new(py)
        .args(["-m", "veripaper", "project"])
        .arg(&d)
        .env("PYTHONPATH", &agents_dir)
        .stdout(log.try_clone().map_err(err)?)
        .stderr(log)
        .spawn()
        .map_err(err)?;
    emit(&d.join("events.jsonl"), "server", "run.started", json!({"pid": child.id()}));
    Ok(Json(json!({"started": true, "pid": child.id()})))
}

/// Tail events.jsonl as Server-Sent Events. Sends the backlog first.
async fn events(AxPath(id): AxPath<String>) -> Result<Sse<impl Stream<Item = Result<Event, Infallible>>>, (StatusCode, String)> {
    let d = project_dir(&id)?;
    let file = d.join("events.jsonl");
    let stream = async_stream(file);
    Ok(Sse::new(stream).keep_alive(KeepAlive::default()))
}

fn async_stream(file: PathBuf) -> impl Stream<Item = Result<Event, Infallible>> {
    let (tx, rx) = tokio::sync::mpsc::channel::<Result<Event, Infallible>>(256);
    tokio::spawn(async move {
        let mut pos = 0usize;
        loop {
            if let Ok(s) = tokio::fs::read_to_string(&file).await {
                if s.len() > pos {
                    for line in s[pos..].lines().filter(|l| !l.trim().is_empty()) {
                        if tx.send(Ok(Event::default().data(line))).await.is_err() {
                            return; // client went away
                        }
                    }
                    pos = s.len();
                }
            }
            tokio::time::sleep(Duration::from_millis(400)).await;
        }
    });
    tokio_stream::wrappers::ReceiverStream::new(rx)
}

#[derive(Deserialize)]
struct SearchQ {
    q: String,
    paper: String,
    #[serde(default)]
    k: Option<usize>,
}

async fn search(AxPath(id): AxPath<String>, Query(q): Query<SearchQ>) -> ApiResult {
    let d = project_dir(&id)?;
    let idx = inside(&d.join("derived"), &q.paper)?.join("index");
    let store = VectorStore::open(&idx).map_err(err)?;
    let hits = store.search(&q.q, None, q.k.unwrap_or(8), None);
    Ok(Json(json!(hits)))
}

async fn worker(AxPath(id): AxPath<String>, Json(req): Json<sandbox::WorkerReq>) -> ApiResult {
    let d = project_dir(&id)?;
    let res = tokio::task::spawn_blocking(move || {
        let r = sandbox::run(req, &d.join("runs").join("workers"));
        if let Ok(w) = &r {
            emit(&d.join("events.jsonl"), "worker", "worker.done", json!({"id": w.id, "exit": w.exit_code, "ms": w.ms}));
        }
        r
    })
    .await
    .map_err(err)?
    .map_err(err)?;
    Ok(Json(json!(res)))
}

#[derive(Deserialize)]
struct WebFetch {
    url: String,
}

async fn web_fetch(Json(b): Json<WebFetch>) -> ApiResult {
    let cache = config::workspace().join("web_cache");
    let page = tokio::task::spawn_blocking(move || browser::fetch(&b.url, &cache)).await.map_err(err)?.map_err(err)?;
    Ok(Json(json!(page)))
}

#[derive(Deserialize)]
struct WebSearch {
    q: String,
    #[serde(default)]
    max: Option<usize>,
}

async fn web_search(Json(b): Json<WebSearch>) -> ApiResult {
    let r = tokio::task::spawn_blocking(move || browser::search(&b.q, b.max.unwrap_or(8))).await.map_err(err)?.map_err(err)?;
    Ok(Json(json!(r)))
}

/// Which LLM provider a run would use right now (Gemini, local Ollama or
/// offline). The python side owns that logic, so ask it.
async fn llm_status() -> ApiResult {
    let py = config::var("VERIPAPER_PYTHON", "python3");
    let agents_dir = std::fs::canonicalize(config::var("VERIPAPER_AGENTS_DIR", "./agents")).map_err(err)?;
    let out = tokio::task::spawn_blocking(move || {
        std::process::Command::new(py).args(["-m", "veripaper", "llm-status"]).env("PYTHONPATH", &agents_dir).output()
    })
    .await
    .map_err(err)?
    .map_err(err)?;
    let v: Value = serde_json::from_slice(&out.stdout).map_err(|_| err(String::from_utf8_lossy(&out.stderr).chars().take(400).collect::<String>()))?;
    Ok(Json(v))
}
