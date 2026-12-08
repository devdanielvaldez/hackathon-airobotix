# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# LLM access. Gemini over plain REST (urllib) so there is no SDK dependency.
# Two tiers: "fast" for extraction/classification, "reasoning" for judging
# evidence and writing. Every call is cached on disk and counted against the
# per-paper budget, which is how we keep speed and cost predictable.
#
# Without GEMINI_API_KEY the Offline backend is used: it returns None and the
# callers fall back to deterministic heuristics (and say "Cannot be assessed"
# instead of guessing).

import base64
import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from .config import env, env_num, llm_enabled

API = "https://generativelanguage.googleapis.com/v1beta/models"

# USD per 1M tokens (input, output). Override via env if prices move.
PRICES = {
    "pro": (env_num("VERIPAPER_PRICE_PRO_IN", 1.25), env_num("VERIPAPER_PRICE_PRO_OUT", 10.0)),
    "flash": (env_num("VERIPAPER_PRICE_FLASH_IN", 0.30), env_num("VERIPAPER_PRICE_FLASH_OUT", 2.50)),
}


class BudgetExceeded(RuntimeError):
    pass


class Budget:
    """Tokens / dollars / wall time for one paper. Shared by all its agents."""

    def __init__(self):
        self.max_tokens = env_num("VERIPAPER_MAX_TOKENS_PER_PAPER", 400000)
        self.max_usd = env_num("VERIPAPER_MAX_USD_PER_PAPER", 0.60)
        self.max_secs = env_num("VERIPAPER_MAX_MINUTES_PER_PAPER", 8) * 60
        self.t0 = time.time()
        self.tokens_in = self.tokens_out = 0
        self.usd = 0.0
        self.calls = self.cache_hits = 0
        self._lock = threading.Lock()

    def charge(self, model, tin, tout):
        tier = "pro" if "pro" in model else "flash"
        pin, pout = PRICES[tier]
        with self._lock:
            self.tokens_in += tin
            self.tokens_out += tout
            self.usd += tin / 1e6 * pin + tout / 1e6 * pout
            self.calls += 1

    def remaining_ok(self):
        return (
            self.tokens_in + self.tokens_out < self.max_tokens
            and self.usd < self.max_usd
            and time.time() - self.t0 < self.max_secs
        )

    def report(self):
        return {
            "calls": self.calls,
            "cache_hits": self.cache_hits,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "usd": round(self.usd, 4),
            "seconds": round(time.time() - self.t0, 1),
        }


class LLM:
    def __init__(self, budget, cache_dir):
        self.budget = budget
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.enabled = llm_enabled()
        self.key = env("GEMINI_API_KEY")
        self.models = {"fast": env("VERIPAPER_MODEL_FAST", "gemini-2.5-flash"), "reasoning": env("VERIPAPER_MODEL_REASONING", "gemini-2.5-pro")}
        self.temperature = env_num("VERIPAPER_LLM_TEMPERATURE", 0.1)

    @property
    def name(self):
        return f"gemini ({self.models['fast']} / {self.models['reasoning']})" if self.enabled else "offline (no LLM)"

    def _post(self, url, body, retries=4):
        data = json.dumps(body).encode()
        for attempt in range(retries):
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "x-goog-api-key": self.key})
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                # 429 / 5xx -> back off and retry, anything else is our bug
                if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                    time.sleep(2 ** attempt + 0.5)
                    continue
                raise RuntimeError(f"gemini http {e.code}: {e.read()[:400]!r}")
            except urllib.error.URLError:
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)
                    continue
                raise

    def json(self, prompt, system="", tier="fast", images=(), max_out=8192):
        """Ask for a JSON answer. Returns the parsed object, or None offline."""
        if not self.enabled:
            return None
        if not self.budget.remaining_ok():
            raise BudgetExceeded(json.dumps(self.budget.report()))
        model = self.models[tier]
        parts = [{"text": prompt}]
        for img in images:
            p = Path(img)
            mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
            parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(p.read_bytes()).decode()}})
        body = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": self.temperature, "responseMimeType": "application/json", "maxOutputTokens": max_out},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}

        key = hashlib.sha256((model + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:32]
        cf = self.cache / f"{key}.json"
        if cf.exists():
            self.budget.cache_hits += 1
            return json.loads(cf.read_text())

        r = self._post(f"{API}/{model}:generateContent", body)
        um = r.get("usageMetadata", {})
        self.budget.charge(model, um.get("promptTokenCount", 0), um.get("candidatesTokenCount", 0) + um.get("thoughtsTokenCount", 0))
        try:
            text = r["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError):
            raise RuntimeError(f"empty gemini response: {json.dumps(r)[:300]}")
        out = _parse_json(text)
        cf.write_text(json.dumps(out))
        return out

    def embed(self, texts):
        """Batch embeddings, or None offline (the core keeps its hash vectors)."""
        if not self.enabled or not texts:
            return None
        model = env("VERIPAPER_MODEL_EMBED", "text-embedding-004")
        out = []
        for i in range(0, len(texts), 100):
            batch = texts[i : i + 100]
            body = {"requests": [{"model": f"models/{model}", "content": {"parts": [{"text": t[:8000]}]}} for t in batch]}
            r = self._post(f"{API}/{model}:batchEmbedContents", body)
            out.extend(e["values"] for e in r["embeddings"])
        return out


def _parse_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("\n") + 1 :]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # last resort: grab the outermost {...}
        a, b = text.find("{"), text.rfind("}")
        if a >= 0 and b > a:
            return json.loads(text[a : b + 1])
        raise
