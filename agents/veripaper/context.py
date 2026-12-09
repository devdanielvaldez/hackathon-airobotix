# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# PaperContext bundles everything an agent needs for one paper, and the
# Toolbox is the set of actions agents can take. Every tool call is logged and
# anything produced (worker scripts, fetched pages, outputs) is a file in the
# run folder, so a reviewer can retrace each step.

import json
import re
from pathlib import Path

from . import core
from .events import EventLog
from .llm import LLM, Budget
from .tools.literature import Literature

OBS_LIMIT = 6000  # chars of tool output fed back to the model per step


class PaperContext:
    def __init__(self, paper_id, paper_dir, derived, run_dir, log_path, workspace):
        self.paper_id = paper_id
        self.paper_dir = Path(paper_dir)
        self.derived = Path(derived)
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.workspace = Path(workspace)
        self.log = EventLog(Path(log_path))
        self.budget = Budget()
        self.llm = LLM(self.budget, self.workspace / "cache" / "llm", log=self.log)
        self.lit = Literature(self.workspace / "cache" / "literature")
        self.inventory = json.loads((self.derived / "inventory.json").read_text())

    # quick views used to brief agents
    def files_brief(self):
        lines = []
        for f in self.inventory["files"]:
            s = f"- {f['path']} ({f['kind']}"
            if f.get("pages"):
                s += f", {f['pages']} pages"
            if f.get("sheets"):
                s += ", sheets: " + "; ".join(f"{sh['name']}→tables/{sh['csv']} [{sh['rows']}x{sh['cols']}]" for sh in f["sheets"][:12])
            if f.get("images"):
                s += f", {len(f['images'])} images"
            s += ")"
            if f.get("description"):
                s += f" — user note: {f['description']}"
            for n in f.get("notes", []):
                s += f" [note: {n}]"
            lines.append(s)
        return "\n".join(lines)

    def captions_brief(self):
        caps = self.inventory.get("tables", []) + self.inventory.get("figures", [])
        return "\n".join(f"- {c['label']} ({c['file']} p.{c['page']}): {c['text'][:160]}" for c in caps)

    def page_text(self, file, page):
        stem = file.replace("/", "_").replace(".", "_")
        p = self.derived / "pages" / f"{stem}_p{int(page):03d}.txt"
        return p.read_text() if p.exists() else None

    def readme(self):
        p = self.paper_dir / "README.md"
        return p.read_text() if p.exists() else ""


class Toolbox:
    """Tools agents can call. Names + docs are shown to the model verbatim."""

    DOCS = {
        "search_paper": "search_paper(query, k=6, file=None) — hybrid search over every chunk of this paper (pdfs, tables, code). Returns text + exact locators.",
        "read_page": "read_page(file, page) — full text of one pdf page.",
        "read_table": "read_table(csv, max_rows=60) — a normalized table from tables/ (see the inventory). Rows are numbered like the source file.",
        "run_python": "run_python(code, purpose) — run a python script in a sandbox. Input tables are in ./inputs/ (normalized csv) plus the raw data files. Print your results. `from veristats import *` is always available (p_from_z/t/chi2/f/r, two_prop_test, allele_freq_test, chi2_contingency, fisher_exact, odds_ratio, relative_risk, wilson_ci, diff_z, p_from_ci, se_from_ci, ci_symmetry_log, auc_se_hanley, grim, rounds_to). pandas/numpy/scipy may be present; fall back to veristats + stdlib if import fails.",
        "look_at_image": "look_at_image(name, question) — ask the vision model about an extracted figure (names from the inventory images list).",
        "pubmed_search": "pubmed_search(query, n=8) — PubMed search, returns pmid/title/year/doi.",
        "pubmed_abstract": "pubmed_abstract(pmid) — abstract + errata/retraction notices.",
        "openalex_search": "openalex_search(query, n=8) — OpenAlex works search.",
        "openalex_work": "openalex_work(doi) — metadata incl. is_retracted and citation count.",
        "openalex_citing": "openalex_citing(work_id, query=None, n=8) — papers citing a work (e.g. query='replication').",
        "gene_info": "gene_info(symbol) — NCBI Gene summary.",
        "web_search": "web_search(query, n=6) — general web search (use literature tools first).",
        "fetch_url": "fetch_url(url) — read a web page as text.",
    }

    def __init__(self, ctx: PaperContext, agent_name: str):
        self.ctx = ctx
        self.agent = agent_name
        self.worker_root = ctx.run_dir / "workers"
        self.workers = []

    def call(self, tool, args):
        fn = getattr(self, "t_" + tool, None)
        if fn is None or tool not in self.DOCS:
            return {"error": f"unknown tool {tool}"}
        self.ctx.log.emit(self.agent, "tool", tool=tool, args={k: (v if len(str(v)) < 200 else str(v)[:200] + "…") for k, v in args.items()})
        try:
            out = fn(**args)
        except TypeError as e:
            out = {"error": f"bad arguments: {e}"}
        except Exception as e:  # tools fail all the time (network, bad code); the agent should see it
            out = {"error": str(e)[:1000]}
        txt = json.dumps(out, default=str, ensure_ascii=False)
        return txt if len(txt) <= OBS_LIMIT else txt[:OBS_LIMIT] + " …[truncated]"

    # ---- paper ----
    def t_search_paper(self, query, k=6, file=None):
        hits = core.search(self.ctx.derived, query, k=int(k), file=file)
        return [{"cite": h["cite"], "loc": h["loc"], "kind": h["kind"], "text": h["text"][:900]} for h in hits]

    def t_read_page(self, file, page):
        t = self.ctx.page_text(file, page)
        return {"file": file, "page": page, "text": t} if t else {"error": "no such page"}

    def t_read_table(self, csv, max_rows=60):
        p = self.ctx.derived / "tables" / Path(csv).name
        if not p.exists():
            return {"error": "no such table; check the inventory"}
        lines = p.read_text(errors="replace").splitlines()
        return {"csv": csv, "total_rows": len(lines), "rows": [f"{i + 1}: {l}" for i, l in enumerate(lines[: int(max_rows)])]}

    def t_run_python(self, code, purpose=""):
        inputs = [str(p) for p in (self.ctx.derived / "tables").glob("*.csv")]
        data = self.ctx.paper_dir / "data"
        if data.exists():
            inputs += [str(p) for p in data.rglob("*") if p.is_file()]
        n = len(self.workers) + 1
        wid = f"{re.sub(r'[^a-z0-9]+', '_', self.agent.lower())}_{n:02d}"
        stats_dir = Path(__file__).resolve().parent / "stats"
        code = f"import sys; sys.path.insert(0, {str(stats_dir)!r})\n" + code
        res = core.worker(self.worker_root, "python", code, inputs=inputs, purpose=purpose, wid=wid)
        self.workers.append(res)
        self.ctx.log.emit(self.agent, "worker", msg=purpose[:100], id=res["id"], exit=res["exit_code"], ms=res["ms"])
        return {"worker_id": res["id"], "exit_code": res["exit_code"], "timed_out": res["timed_out"],
                "stdout": res["stdout"][-3500:], "stderr": res["stderr"][-1500:], "files": res["files"]}

    def t_look_at_image(self, name, question):
        p = self.ctx.derived / "images" / Path(name).name
        if not p.exists() or p.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            return {"error": "image not available in a viewable format"}
        r = self.ctx.llm.json(
            f"Question about this figure from paper {self.ctx.paper_id}: {question}\n"
            'Answer as JSON {"answer": str, "values_read": [str], "uncertain": bool}. Only report what is visible.',
            tier="fast", images=[p])
        return r or {"error": "vision unavailable offline"}

    # ---- literature ----
    def t_pubmed_search(self, query, n=8):
        return self.ctx.lit.pubmed_search(query, int(n))

    def t_pubmed_abstract(self, pmid):
        return self.ctx.lit.pubmed_abstract(str(pmid))

    def t_openalex_search(self, query, n=8):
        return self.ctx.lit.openalex_search(query, int(n))

    def t_openalex_work(self, doi):
        return self.ctx.lit.openalex_work(doi)

    def t_openalex_citing(self, work_id, query=None, n=8):
        return self.ctx.lit.openalex_citing(work_id, query, int(n))

    def t_gene_info(self, symbol):
        return self.ctx.lit.gene(symbol)

    # ---- web ----
    def t_web_search(self, query, n=6):
        return core.websearch(query, int(n))

    def t_fetch_url(self, url):
        p = core.fetch(url, self.ctx.workspace / "web_cache")
        return {"url": p["final_url"], "status": p["status"], "title": p.get("title"), "text": p["text"][:5000]}
