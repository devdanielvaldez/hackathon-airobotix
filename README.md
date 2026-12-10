# VeriPaper

**Peer review of scientific papers by agents that redo the analysis and cite every piece of evidence.**

Daniel Valdez · <hello@daniel-valdez.com> · AI Robotix Hackathon 2026

VeriPaper reads a paper together with its data, supplements and code. It pulls out the main claims, spins up specialist agents that **recompute the numbers in a sandbox**, appraises the methods against the reporting guideline that fits the study, and writes one dossier per paper plus a summary of the whole collection.

I built it around one rule: **a finding without a verifiable source does not exist.** Every quote in a dossier is checked by a deterministic verifier against the exact page, table rows or code lines it claims to come from. Quotes it can't find are thrown out, and a verdict left without evidence is downgraded to *Cannot be assessed*.

---

## Contents

1. [Quick start](#quick-start)
2. [How it works](#how-it-works)
3. [Architecture](#architecture)
4. [The research pipeline](#the-research-pipeline)
5. [What a dossier contains](#what-a-dossier-contains)
6. [Language models: Gemini first, Ollama as fallback](#language-models-gemini-first-ollama-as-fallback)
7. [Deterministic checks (no LLM)](#deterministic-checks-no-llm)
8. [The web UI](#the-web-ui)
9. [API](#api)
10. [Configuration](#configuration)
11. [Repository layout](#repository-layout)
12. [Measured runs](#measured-runs)
13. [Documented failures and known limits](#documented-failures-and-known-limits)
14. [Tests](#tests)

---

## Quick start

Requirements: **Rust ≥ 1.80**, **Python ≥ 3.10**, **Node ≥ 18** (only for the UI). The Python layer uses the standard library only, with no `pip install`.

```bash
git clone https://github.com/devdanielvaldez/hackathon-airobotix.git
cd hackathon-airobotix
cp .env.example .env            # add GEMINI_API_KEY (optional, see below)
```

### Option A: web UI (recommended)

```bash
./run.sh ui                     # builds core + UI on first run, then serves both
open http://127.0.0.1:8787
```

Create a project → **Files** → import the hackathon folder (e.g. `/path/to/AI_Robotix_Hackathon_Papers`) → **Overview** → *Ingest* → *Start review*. Follow it live in **Activity**.

### Option B: one command, no UI

```bash
./run.sh /path/to/papers                # one paper folder, or a collection (one subfolder per paper)
./run.sh /path/to/papers --out ./output
```

### Option C: Docker

```bash
PAPERS=/path/to/papers docker compose run --rm review /papers   # dossiers in ./output
docker compose up api                                           # API on :8787
```

The image ships pandas, scipy, statsmodels and R for the sandbox workers.

### Which model will it use?

| What you have | What runs |
|---|---|
| `GEMINI_API_KEY` with credits | Google Gemini (`gemini-3.8-flash` for reasoning, `gemini-3.5-flash-lite` for quick tasks) |
| Key without credits / invalid / out of quota | Each call falls through to **local Ollama** automatically |
| No key, Ollama running | Ollama only |
| Nothing | **Offline mode**: ingest, index, claim location, statcheck, data cross-check. No verdicts; it says so explicitly instead of guessing |

For local models I use (Intel i7 / 16 GB, CPU only):

```bash
ollama pull qwen2.5:7b qwen2.5:3b qwen2.5vl:3b
```

The UI shows the active provider in the top bar. Every dossier records which provider and which models produced it.

---

## How it works

```mermaid
flowchart LR
    A[Paper folder<br/>PDF · data · code · README] --> B[Ingest<br/>Rust]
    B --> C[Index + inventory]
    C --> D[Deterministic checks<br/>statcheck · data↔paper]
    C --> E[Claim extraction]
    D --> F
    E --> F[Orchestrator<br/>plans specialists]
    F --> G1[methods_reviewer]
    F --> G2[stats_reproducer]
    F --> G3[data_auditor]
    F --> G4[literature_scout]
    F --> G5[domain_expert_*]
    G1 & G2 & G3 & G4 & G5 --> H[Gap round<br/>gap_closer]
    H --> I[Methods appraisal<br/>reporting guideline + risk of bias]
    I --> J[Citation verifier<br/>Rust]
    J --> K[Merge verdicts]
    K --> L[Skeptic]
    L --> M[Certainty · reproducibility<br/>calibrated recommendation]
    M --> N[(dossier.md / .json)]
    N --> O[Collection summary]
```

Three ideas drive the design:

- **Reproduce, don't summarise.** Agents get a sandbox with the paper's tables mounted in `./inputs` and a pure-Python stats library pre-imported. When the data allows it, they recompute instead of paraphrasing.
- **Traceability is enforced by code, not by prompt.** Models are asked for verbatim quotes, but a Rust verifier decides whether those quotes exist.
- **Calibrated judgement.** Unknown is a valid answer. Missing evidence becomes *Cannot be assessed*; ties go to *Contradicted*; a skeptic can only weaken verdicts; and a deterministic rule caps the recommendation when the evidence doesn't support it.

---

## Architecture

```mermaid
flowchart TB
    subgraph UI["web/ — React + TypeScript + Tailwind"]
        U1[Projects · Files · Live flow<br/>Dossiers · Collection · Search]
        U2[In-app viewer<br/>PDF · CSV · JSON tree · Markdown · transcripts]
    end

    subgraph CORE["core/ — Rust binary `veripaper`"]
        S[HTTP API + SSE<br/>axum]
        IN[ingest<br/>PDF per page, sections, captions,<br/>images, XLSX→CSV, code by lines]
        ST[store<br/>embedded vector index<br/>f32 matrix + jsonl, hybrid search]
        VE[verify<br/>quote ↔ location checker]
        SB[sandbox<br/>CPU/time/output-limited workers]
        BR[browser<br/>HTTP→text, PDF→text, cache, rate limit]
    end

    subgraph PY["agents/ — Python orchestration (stdlib only)"]
        OR[orchestrator · specialists · gap round · skeptic]
        AP[appraisal · certainty · provenance]
        LL[llm<br/>Gemini REST · Ollama fallback · disk cache · budget]
        STATS[veristats · statcheck · crosscheck]
        LIT[PubMed · NCBI Gene · OpenAlex]
    end

    U1 & U2 <-->|HTTP / SSE| S
    S -->|spawns| OR
    OR <-->|subprocess JSON| IN & ST & VE & SB & BR
    OR --> AP
    OR --> LL
    OR --> STATS
    OR --> LIT
    LL -->|primary| G[(Google Gemini)]
    LL -->|fallback| O[(Ollama local)]
```

**Why the split.** Everything heavy and repetitive (parsing, search, code execution, network) is in Rust and parallelised with rayon. Ingesting the five starter papers, about 4,700 chunks, takes seconds. Reasoning lives in Python because that's where prompts and flows change every hour during a hackathon.

**One event log.** Rust and Python both append to the same `events.jsonl`. The API streams it over SSE, and that's what drives the live view in the UI.

---

## The research pipeline

```mermaid
sequenceDiagram
    autonumber
    participant P as Pipeline
    participant R as Rust core
    participant O as Orchestrator
    participant A as Specialists (parallel)
    participant W as Sandbox workers
    participant V as Verifier
    participant S as Skeptic

    P->>R: ingest(paper) → inventory, pages, tables, index
    P->>P: statcheck + data↔paper cross-check (no LLM)
    P->>O: extract 3–8 main claims (with location + verbatim quote)
    O->>O: plan agents from what exists (no data → no data agent…)
    par each specialist
        A->>R: search_paper / read_page / read_table
        A->>W: run_python (tables mounted, veristats imported)
        A->>A: PubMed · OpenAlex · NCBI Gene · web
    end
    A-->>P: assessments + evidence + checks + problems
    P->>A: gap_closer for claims still "Cannot be assessed"
    P->>P: methods appraisal (guideline checklist + risk of bias)
    P->>V: verify every quote against its claimed location
    V-->>P: exact / fuzzy / moved (relocated) / not_found (dropped)
    P->>S: cross-examine every strong verdict
    S-->>P: weaken or keep (never strengthen)
    P->>P: certainty per claim, reproducibility, calibrated recommendation
    P-->>P: dossier.md + dossier.json + provenance
```

### Agents

| Agent | Created when | Job |
|---|---|---|
| `methods_reviewer` | always | design, controls, confounding, multiple testing, selection bias |
| `stats_reproducer` | numbers allow recomputation | p-values, CIs, ORs, AUCs recomputed in a worker |
| `data_auditor` | tables supplied | supplied data vs. reported tables, cell by cell |
| `code_reproducer` | code supplied | runs the code, compares outputs with the paper |
| `figure_checker` | figures/tables present | text ↔ table ↔ caption consistency; vision on extracted figures |
| `literature_scout` | always | errata, retractions, replications, shared cohorts |
| `domain_expert_<field>` | the orchestrator decides | invented on the fly for the paper's field |
| `gap_closer` | claims left unassessed and material exists | second pass, told *why* the first pass failed |

Each agent is a plain loop: the model answers in JSON with either an action (`{"tool", "args"}`) or a final report. Older tool results are compacted so long runs don't resend the same tables every turn. When the paper's budget hits 80 %, agents are told to wrap up so their work still lands in a report.

### How verdicts are merged

```mermaid
flowchart TD
    A[All assessments for a claim] --> B{evidence survived<br/>the verifier?}
    B -- no --> C[downgrade to<br/>Cannot be assessed]
    B -- yes --> D[strong verdicts]
    C --> D
    D --> E{any strong verdict?}
    E -- no --> F[Cannot be assessed · low]
    E -- yes --> G[highest confidence wins<br/>tie → Contradicted]
    G --> H{verdicts differ?}
    H -- yes --> I[flag: agents disagree]
    H -- no --> J
    I --> J[Skeptic review]
    J --> K{holds?}
    K -- no --> L[lower confidence /<br/>back to Cannot be assessed]
    K -- yes --> M[keep]
    L & M --> N[GRADE-style certainty]
```

---

## What a dossier contains

Sections 1–7 follow the hackathon template; the appendices are what make the dossier useful to a scientist.

| # | Section | Source |
|---|---|---|
| — | Header table: study type, guideline + completeness, reproducibility, **language model used**, recommendation | computed |
| 1 | Summary (≤ 150 words, trimmed by code) | LLM |
| 2 | Main claims, numbered, each with its location | LLM + verifier |
| 3 | Evidence check: verdict, confidence, **certainty of evidence**, rationale, reproduction, verified quotes, related automatic stat checks, skeptic notes | agents + verifier |
| 4 | Data and code check: verified / failed / could not run | workers + deterministic |
| 5 | Reporting gaps: *documented problems* kept separate from *missing information* | agents + rules |
| 6 | Questions for the authors (deduplicated, ≤ 8) | LLM |
| 7 | Recommendation + confidence + rationale (with calibration note if a rule changed it) | LLM + rule |
| A | **Methods appraisal**: checklist for the matching guideline, risk of bias per domain, threats to validity | LLM + verifier |
| B | **Provenance and limitations of this review**: provider, every model with calls and tokens, cache hits, retries, fallbacks, cost, time, citations checked/rejected, declared limitations | computed |

Citations look like `[paper_id | paper.pdf p.3 §Results Table 2]` or `[paper_id | data/table1.csv rows 4-9]`. In the UI they open the source at that exact page.

### Reporting guideline selection

```mermaid
flowchart LR
    T[study type + field + text] --> Q1{systematic review /<br/>meta-analysis?}
    Q1 -- yes --> PRISMA
    Q1 -- no --> Q2{randomised trial?}
    Q2 -- yes --> CONSORT
    Q2 -- no --> Q3{diagnostic / prognostic /<br/>biomarker?}
    Q3 -- yes --> STARD
    Q3 -- no --> Q4{sequencing / omics?}
    Q4 -- yes --> OMICS[OMICS · MINSEQE-style]
    Q4 -- no --> Q5{genetic association?}
    Q5 -- yes --> STREGA
    Q5 -- no --> Q6{animal / in vitro?}
    Q6 -- yes --> ARRIVE
    Q6 -- no --> STROBE
```

Each guideline has ten key items. The model marks each item *reported / partially / not reported / unclear* and has to quote where; those quotes go through the same verifier. Risk of bias is judged on five domains: selection, measurement, confounding, missing data and selective reporting.

### Certainty of evidence (GRADE-style, deterministic)

| Starts at | Downgraded one level for |
|---|---|
| **high** if the supporting agent recomputed it in a worker · **moderate** otherwise | fewer than 2 verified citations · agents disagreed · weakened by the skeptic · low reviewer confidence |

*Cannot be assessed* is always **insufficient**.

### Recommendation calibration

The model proposes a recommendation; then a rule checks it against the evidence:

| Condition | Effect |
|---|---|
| a data/stat check failed, or guideline completeness < 50 % | at least *Minor revision* |
| a domain at **high** risk of bias, or a main claim contradicted | at least *Major revision* |
| any claim unassessed or any of the above | confidence capped at *medium* |
| more than half the claims unassessed | confidence *low* |

When the rule changes something, the dossier says what changed and why.

---

## Language models: Gemini first, Ollama as fallback

```mermaid
stateDiagram-v2
    [*] --> Cache
    Cache --> Done: hit (keeps the model that answered originally)
    Cache --> Gemini: miss
    Gemini --> Done: 200
    Gemini --> Gemini: 429 → wait retryDelay · 5xx → backoff
    Gemini --> NextModel: 404 · 403 · no billing / credits · daily quota
    Gemini --> Nudge: MALFORMED_FUNCTION_CALL / empty
    Nudge --> Done
    Nudge --> NextModel
    NextModel --> Gemini: next model in chain
    NextModel --> Ollama: chain exhausted
    Ollama --> Done
    Ollama --> Error: not running
    note right of Ollama
        Gemini is skipped for
        VERIPAPER_GEMINI_RETRY_AFTER_SECS
        once it has failed
    end note
```

- **Model chain:** `VERIPAPER_MODEL_REASONING` → `VERIPAPER_MODEL_FALLBACKS` (default `gemini-3.5-flash,gemini-3.5-flash-lite`).
- **Broken JSON** (usually a `MAX_TOKENS` cut) gets one repair request with a bigger window.
- **Budget per paper** in tokens, USD and minutes. Agents stop at 100 %; claim extraction, appraisal and synthesis may use a 25 % reserve so a run never ends without a dossier. On Ollama tokens are free and the time budget is stretched (`VERIPAPER_OLLAMA_TIME_FACTOR`).
- **Provenance:** every provider switch is an event (`llm.provider`), and cached answers remember which model produced them. The dossier states *Google Gemini*, *Ollama (local)* or both, model by model.
- `python -m veripaper llm-status` (and `GET /api/llm/status`) reports what a run would use right now. It sends a 1-token request to Gemini, because that's the only reliable way to know the key still has credits.

---

## Deterministic checks (no LLM)

These always run, cost nothing, and are handed to the agents as hints.

- **`veristats`** (`agents/veripaper/stats/veristats.py`): a pure-Python stats library, accurate to ~1e-10 on the distributions. Normal, t, χ² and F; p-values from z/t/χ²/F/r; two-proportion test; χ² contingency; Fisher exact; OR/RR with CIs; Wilson CI; Z of a difference; p from a CI; log-scale CI symmetry; Hanley–McNeil AUC SE; GRIM; rounding intervals. It is imported automatically in every worker, so agents don't depend on scipy being there.
- **Statcheck** (`stats/statcheck.py`): finds reported statistics in the text (t, F, χ², Z, r, OR/HR/RR with CIs, "a ± se vs b ± se (Z = …)"), recomputes them with rounding taken into account, and flags inconsistencies and **decision errors** (when the error flips significance at 0.05). Every result is cited with page and literal text.
- **Data ↔ paper cross-check** (`stats/crosscheck.py`): looks for each supplied table's distinctive values in the paper text and reports where they appear and where they don't. Raw-data sheets are marked "needs re-analysis" rather than failed.
- **Readability check:** every supplied table is loaded in a worker; binary formats it can't parse (e.g. `.rda`) are reported as *not run*, not silently skipped.

A real example from Strittmatter 1993, p.1: the paper reports 0.50 ± 0.06 vs 0.16 ± 0.03 with **Z = 2.44**. With those numbers, (m1 − m2)/√(se1² + se2²) = **5.07**. Statcheck flags it as a documented problem: the ± values may be standard deviations rather than standard errors, or a different test was used. The p = 0.014 is consistent with Z = 2.44.

---

## The web UI

`./run.sh ui` serves it on `:8787`. For development with hot reload:

```bash
./core/target/release/veripaper serve      # terminal 1 — API
cd web && npm install && npm run dev       # terminal 2 — http://localhost:5173 (proxies /api)
```

| Module | What it gives you |
|---|---|
| **Overview** | KPIs (papers, claims, verified citations, cost/time), verdict donut, per-paper verdict bars with the provider that produced each dossier, ingest/review buttons, pipeline progress |
| **Files** | import a local folder in the hackathon layout, or drag & drop files with a per-file description that is passed to the agents |
| **Activity → Live flow** | the run as it happens: stage rail, orchestrator → specialists (each showing the tool it's calling right now) → verifier → skeptic → dossier. Click an agent for its full transcript, click any event to inspect it, pause the view to look closer |
| **Activity → Full log** | the raw `events.jsonl` stream with a filter, agent status, and every LLM provider switch |
| **Dossiers** | per paper: header with recommendation, guideline score, reproducibility and model; tabs for *Evidence*, *Methods* (checklist + risk of bias), *Data & code*, *Gaps & questions*, *Provenance* |
| **Collection** | verdict matrix across papers, plus the cross-paper synthesis (conflicts, shared cohorts, further evidence) |
| **Search** | hybrid search over one paper's index with exact locators |

**File viewer.** Every file (sources, dossiers, worker outputs, transcripts) opens in a side panel with a *View* / *Raw* toggle. PDFs open at the cited page, CSVs show as tables, JSON as a collapsible tree, JSONL agent transcripts as a step timeline (decision → tool call → result), and Markdown rendered and sanitised.

**Provider indicator.** The pill in the top bar shows *Google Gemini*, *Ollama local* or *offline*, plus the model. During a run it follows the live events; click it to probe both providers.

---

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | liveness |
| GET | `/api/llm/status` | active provider, Gemini and Ollama availability, models |
| GET/POST | `/api/projects` | list / create projects |
| GET/PATCH | `/api/projects/{id}` | project with papers, inventories and dossier flags / update context |
| POST | `/api/projects/{id}/upload` | multipart: `paper`, `subdir`, `description`, `file`… |
| POST | `/api/projects/{id}/import` | `{ "path": "/local/folder" }` |
| POST | `/api/projects/{id}/describe` | per-file description |
| GET | `/api/projects/{id}/files` · `/file?path=` | list files / read one (agent HTML is never rendered inline) |
| POST | `/api/projects/{id}/ingest` | parse + index every paper |
| POST | `/api/projects/{id}/run` | start the Python orchestrator in the background |
| GET | `/api/projects/{id}/events` | **SSE** stream of `events.jsonl` (backlog first) |
| GET | `/api/projects/{id}/search?paper=&q=&k=` | hybrid search |
| POST | `/api/projects/{id}/worker` | run a sandboxed script |
| POST | `/api/web/fetch` · `/api/web/search` | the agents' own browser |

---

## Configuration

Everything is an environment variable. `.env.example` has the full list with defaults.

| Group | Variables |
|---|---|
| Provider | `GEMINI_API_KEY`, `VERIPAPER_LLM_PROVIDER` (`gemini`\|`ollama`\|`offline`), `VERIPAPER_LLM_FALLBACK` |
| Gemini models | `VERIPAPER_MODEL_REASONING`, `VERIPAPER_MODEL_FAST`, `VERIPAPER_MODEL_FALLBACKS`, `VERIPAPER_MODEL_EMBED`, `VERIPAPER_THINKING_LEVEL` |
| Ollama | `VERIPAPER_OLLAMA_URL`, `VERIPAPER_OLLAMA_MODEL_{REASONING,FAST,VISION}`, `VERIPAPER_OLLAMA_NUM_CTX`, `VERIPAPER_OLLAMA_TIMEOUT_SECS`, `VERIPAPER_OLLAMA_MAX_PROMPT_CHARS`, `VERIPAPER_GEMINI_RETRY_AFTER_SECS` |
| Budget per paper | `VERIPAPER_MAX_TOKENS_PER_PAPER`, `VERIPAPER_MAX_USD_PER_PAPER`, `VERIPAPER_MAX_MINUTES_PER_PAPER`, `VERIPAPER_BUDGET_RESERVE`, `VERIPAPER_AGENT_WRAPUP_AT` |
| Agents | `VERIPAPER_MAX_AGENTS`, `VERIPAPER_AGENT_MAX_STEPS`, `VERIPAPER_GAP_ROUND_UNDER`, `VERIPAPER_GAP_MAX_STEPS`, `VERIPAPER_PARALLEL_PAPERS`, `VERIPAPER_LLM_CONCURRENCY` |
| Literature | `NCBI_API_KEY`, `NCBI_EMAIL`, `OPENALEX_API_KEY` |
| Sandbox | `VERIPAPER_WORKER_TIMEOUT_SECS`, `VERIPAPER_WORKER_CPU_SECS`, `VERIPAPER_WORKER_MAX_OUTPUT_KB`, `VERIPAPER_WORKER_PYTHON`, `VERIPAPER_WORKER_RSCRIPT` |
| Index | `VERIPAPER_EMBED_DIM`, `VERIPAPER_CHUNK_CHARS`, `VERIPAPER_CHUNK_OVERLAP`, `VERIPAPER_USE_GEMINI_EMBED` |
| Paths / server | `VERIPAPER_WORKSPACE`, `VERIPAPER_OUTPUT`, `VERIPAPER_CORE_BIN`, `VERIPAPER_HOST`, `VERIPAPER_PORT`, `VERIPAPER_UI_DIST` |

Prices used for the cost estimate can be overridden with `VERIPAPER_PRICE_{PRO,FLASH,LITE}_{IN,OUT}`. Costs are always labelled as estimates.

---

## Repository layout

```
core/                     Rust engine — binary `veripaper`
  src/ingest/             pdf.rs (pages, sections, captions, images) · tabular.rs (csv/xlsx)
  src/store.rs            embedded vector index, hybrid search
  src/verify.rs           citation verifier
  src/sandbox.rs          worker execution with limits
  src/browser.rs          agents' HTTP/PDF browser with cache
  src/server.rs           HTTP API + SSE, serves web/dist
agents/veripaper/         Python orchestration (stdlib only)
  pipeline.py             end-to-end flow per paper and per collection
  agents/orchestrator.py  claim extraction and agent planning
  agents/base.py          tool-using agent loop
  agents/research.py      gap round and skeptic
  appraisal.py            guidelines, risk of bias, certainty, reproducibility, provenance, calibration
  dossier.py              verification, merge, synthesis, markdown
  llm.py                  Gemini + Ollama, cache, budget, status
  context.py              per-paper context and the agents' toolbox
  stats/                  veristats · statcheck · crosscheck
  tools/literature.py     PubMed · NCBI Gene · OpenAlex
web/src/                  React UI
  App.tsx                 shell, projects, provider indicator
  views.tsx               overview, files, dossiers, collection, search
  live.tsx                live pipeline flow and event inspector
  viewer.tsx              in-app file viewer (pdf/csv/json/jsonl/md)
docs/SPEC.md              full system spec
run.sh                    single entry point (`./run.sh <papers>` · `./run.sh ui`)
```

Every run writes:

```
<run>/<paper_id>/
  dossier.md · dossier.json          the review
  claims.json · plan.json            what was extracted and which agents were created
  agents/<name>.jsonl                every step and tool call of every agent
  workers/<id>/                      code executed, stdout, stderr, results
  rejected_citations.json            what the verifier threw out
<run>/collection_summary.md|json
<run>/events.jsonl                   full timeline (Rust + Python)
```

---

## Example dossiers

[`examples/`](examples/) has one dossier per starter paper (`dossier.md` / `dossier.json`, extracted claims, rejected citations) plus [`collection_summary.md`](examples/collection_summary.md).

**How these were produced:** the claims, verdicts, methods appraisal and recommendations were written by hand (manual review), because the Gemini key hit its rate and credit limits before the deadline. Everything else is VeriPaper's: statcheck, the data↔paper cross-check, the table loader, the **citation verifier** (all 72 quotes matched their exact source location, 0 rejected), GRADE-style certainty, the recommendation calibration rule and the renderer. Each dossier states this in its provenance section (`"provider": "Manual review (no language model)"`). Agent-generated dossiers are produced by `./run.sh <papers>` or from the UI.

| Paper | Recommendation | Key finding |
|---|---|---|
| Meigs 2008 | Minor revision | Table 3 C statistics and the Fig. 1B incidence gradient reproduce exactly; cohort 2,434 vs 2,377 unexplained |
| Cohen 2018 (CancerSEEK) | Major revision | 7/812 false positives and the 70% median sensitivity reproduce from Table S5; stage I sensitivity recomputes to 47.7%; case-control design |
| Strittmatter 1993 | Minor revision | ε4 association reproduces and is stronger than reported: Z ≈ 5.1 from the stated numbers vs printed Z = 2.44 |
| Parsons 2008 | Major revision | IDH1 12/105 reproduces; survival benefit rests on 11 patients, unadjusted for age and secondary GBM |
| Mathys 2019 | Minor revision (low confidence) | 24/24 balanced design reproduces; nuclei table covers 47 donors / 79,697 nuclei vs 48 / 80,660 reported |

## Measured runs

Numbers from my machine (Intel i7-8850H, 16 GB, macOS). I'm only listing what I actually measured.

| Run | Result |
|---|---|
| Ingest, all 5 starter papers via the API | ~16 s (≈ 4,700 chunks; Mathys 2019 alone is 4,178 chunks / 14.8 s) |
| Offline review, all 5 papers (ingest cached + statcheck + cross-check + dossiers) | 3.3 s |
| Gemini review, Strittmatter 1993 (5 agents, gap round, appraisal, skeptic) | 525 s · ≈ $0.013 estimated · `gemini-3.5-flash-lite` ×14, `gemini-3.8-flash` ×1, one call fell back to Ollama when Gemini started refusing; the dossier declares *Google Gemini + Ollama (local)* |
| Ollama only, CPU, `qwen2.5-coder:7b` | too slow for full papers on this machine (minutes per call at 7B); usable for testing, not for a five-paper run |

A full five-paper Gemini run with complete timing and cost is still pending (it needs a key with credits).

---

## Documented failures and known limits

**Offline mode took a journal header for a claim.**
In `03_Strittmatter_1993`, the heuristic extractor picked as claim 1: *"USA Vol. 90, pp. 1977-1981, March 1993 Medical Sciences Apolipoprotein E: High-avidity binding…"*.
*Why:* the 1993 PDF is an OCR scan, and the header and title run straight into the abstract with no line breaks. Split into sentences, that block contained "increased", which triggers the conclusion pattern.
*What I did:* added a page-furniture filter (Vol., pp., Proc., DOI, copyright, all-caps author lists). The citation verifier **did not catch it**, because the quote really is on that page. It checks *where* text is, not *whether it is a claim*. That is still a limitation.

**NEJM section headers.** In Meigs 2008, body headings aren't detected as sections because the structured abstract repeats them on page 1, so pages 2–9 are labelled `§Conclusions`. The page number is still correct and remains the primary reference.

**The synthesis step can fail when the provider changes mid-run.** In the Strittmatter Gemini run above, Gemini started refusing partway through. One call went to Ollama, two agents hit their limits, and the synthesis call failed. The dossier was still written with every verified verdict, the recommendation was marked *Not determined*, and the provenance section says exactly what happened. That's the intended behaviour, but it means a paper can end without a recommendation.

**Local models are weaker.** In a test, a 7B local model repeated the paper's Z = 2.44 instead of computing 5.07. Statcheck catches that specific case deterministically, and the verifier drops invented quotes, but judgement quality on Ollama is lower. Dossiers produced locally say so.

**Other limits:** literature tools depend on public APIs and rate limits; `.rda` and other binary formats need an R worker; the skeptic can weaken but not overturn a verdict on its own.

---

## Tests

```bash
cd agents && python3 -m unittest discover tests     # veristats vs scipy reference values
cd web && npm run build                              # type-check + production build
cargo build --release --manifest-path core/Cargo.toml
```

---

© 2026 Daniel Valdez. All rights reserved.
