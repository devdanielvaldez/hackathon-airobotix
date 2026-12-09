# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# Same env vars as the Rust core (see .env.example). Stdlib only on purpose:
# the judges' machine should not need a pile of wheels to run this.

import os
from pathlib import Path


def load_dotenv():
    d = Path.cwd()
    for p in [d, *d.parents]:
        f = p / ".env"
        if f.exists():
            for line in f.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                v = v.split(" #")[0].strip().strip('"')
                os.environ.setdefault(k.strip(), v)
            return


load_dotenv()


def env(key, default=""):
    v = os.environ.get(key, "")
    return v if v else default


def env_num(key, default):
    try:
        return type(default)(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


ROOT = Path(__file__).resolve().parents[2]


def core_bin():
    p = Path(env("VERIPAPER_CORE_BIN", str(ROOT / "core/target/release/veripaper")))
    return p if p.is_absolute() else (ROOT / p).resolve()


def llm_enabled():
    # gemini with a key, or a local ollama as primary/fallback; "offline" forces heuristics
    prov = env("VERIPAPER_LLM_PROVIDER", "gemini")
    if prov == "offline":
        return False
    if prov == "gemini" and env("GEMINI_API_KEY"):
        return True
    if prov == "ollama" or env("VERIPAPER_LLM_FALLBACK", "ollama") == "ollama":
        from .llm import ollama_available
        return ollama_available()
    return False
