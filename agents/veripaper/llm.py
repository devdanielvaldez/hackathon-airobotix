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
import random
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from .config import env, env_num, llm_enabled

API = "https://generativelanguage.googleapis.com/v1beta/models"

# USD per 1M tokens (input, output) by model family. Estimates; override via
# env if prices move. Thinking tokens are billed as output.
PRICES = {
    "pro": (env_num("VERIPAPER_PRICE_PRO_IN", 1.25), env_num("VERIPAPER_PRICE_PRO_OUT", 10.0)),
    "flash": (env_num("VERIPAPER_PRICE_FLASH_IN", 0.30), env_num("VERIPAPER_PRICE_FLASH_OUT", 2.50)),
    "lite": (env_num("VERIPAPER_PRICE_LITE_IN", 0.10), env_num("VERIPAPER_PRICE_LITE_OUT", 0.40)),
}

# one process-wide gate: free-tier keys get rate limited fast when 5 papers x
# 6 agents all talk at once
_GATE = threading.BoundedSemaphore(max(1, env_num("VERIPAPER_LLM_CONCURRENCY", 2)))


def _family(model):
    return "lite" if "lite" in model else "pro" if "pro" in model else "flash"


class BudgetExceeded(RuntimeError):
    pass


class ModelUnavailable(RuntimeError):
    """404 / permission / quota exhausted: try the next model in the chain."""


class RateLimited(ModelUnavailable):
    """Per-minute limit: the key is fine, we're just going too fast."""


class EmptyResponse(RuntimeError):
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
        self.calls = self.cache_hits = self.retries = self.fallbacks = 0
        self.by_model = {}
        self.local = False  # set once a call had to go to ollama
        self._lock = threading.Lock()

    def charge(self, model, tin, tout):
        pin, pout = PRICES[_family(model)]
        with self._lock:
            self.tokens_in += tin
            self.tokens_out += tout
            self.usd += tin / 1e6 * pin + tout / 1e6 * pout
            self.calls += 1
            m = self.by_model.setdefault(model, {"calls": 0, "tokens_in": 0, "tokens_out": 0})
            m["calls"] += 1
            m["tokens_in"] += tin
            m["tokens_out"] += tout

    def cached(self, model):
        with self._lock:
            m = self.by_model.setdefault(model, {"calls": 0, "tokens_in": 0, "tokens_out": 0})
            m["cached"] = m.get("cached", 0) + 1

    def fraction_used(self):
        # local models cost nothing but run on CPU: tokens don't count, time stretches
        secs = self.max_secs * (env_num("VERIPAPER_OLLAMA_TIME_FACTOR", 4.0) if self.local else 1)
        toks = 0 if self.local else (self.tokens_in + self.tokens_out) / max(self.max_tokens, 1)
        return max(toks, self.usd / max(self.max_usd, 1e-9), (time.time() - self.t0) / max(secs, 1))

    def remaining_ok(self, reserve=False):
        # agents stop at 1.0; the dossier steps (claims, synthesis) may dip into
        # a reserve so a run never ends with research done and no dossier
        return self.fraction_used() < (1.0 + env_num("VERIPAPER_BUDGET_RESERVE", 0.25) if reserve else 1.0)

    def report(self):
        return {
            "calls": self.calls,
            "cache_hits": self.cache_hits,
            "retries": self.retries,
            "fallbacks": self.fallbacks,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "usd": round(self.usd, 4),
            "usd_is_estimate": True,
            "seconds": round(time.time() - self.t0, 1),
            "by_model": self.by_model,
            "local_fallback": self.local,
        }


class LLM:
    def __init__(self, budget, cache_dir, log=None):
        self.budget = budget
        self.log = log
        self._last_provider = None
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.enabled = llm_enabled()
        self.key = env("GEMINI_API_KEY")
        self.models = {"fast": env("VERIPAPER_MODEL_FAST", "gemini-3.5-flash-lite"),
                       "reasoning": env("VERIPAPER_MODEL_REASONING", "gemini-3.8-flash")}
        # tried in order when the configured model is gone or out of quota
        self.fallbacks = [m.strip() for m in env("VERIPAPER_MODEL_FALLBACKS", "gemini-3.5-flash,gemini-3.5-flash-lite").split(",") if m.strip()]
        self.temperature = env_num("VERIPAPER_LLM_TEMPERATURE", 0.1)

    @property
    def name(self):
        if not self.enabled:
            return "offline (no LLM)"
        g = f"gemini ({self.models['fast']} / {self.models['reasoning']})"
        local = "ollama (" + ", ".join(m.split(":", 1)[1] for m in self.budget.by_model if m.startswith("ollama:")) + ")"
        if self.budget.local:
            return f"{g} → fallback {local}" if self.budget.by_model.keys() - {m for m in self.budget.by_model if m.startswith("ollama:")} else local
        return g if self.gemini_ok() or not self.ollama_ok() else "ollama (local)"

    def _post(self, url, body, retries=8):
        data = json.dumps(body).encode()
        for attempt in range(retries):
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", "x-goog-api-key": self.key})
            try:
                with _GATE, urllib.request.urlopen(req, timeout=240) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                raw = e.read()[:2000]
                msg = raw.decode(errors="replace")
                # google's per-minute 429 also says "check your plan and billing";
                # only a daily quota, a missing model or a bad key means "go elsewhere"
                rate = e.code == 429 and ("PerMinute" in msg or "retryDelay" in msg) and "PerDay" not in msg
                if e.code in (401, 403, 404) or (e.code == 429 and not rate) or (e.code == 400 and "API_KEY" in msg):
                    raise ModelUnavailable(f"gemini http {e.code}: {msg[:300]}")
                if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                    self.budget.retries += 1
                    time.sleep(_retry_delay(msg, attempt))
                    continue
                if e.code == 429:
                    raise RateLimited(f"gemini http 429 (rate limit): {msg[:300]}")
                raise RuntimeError(f"gemini http {e.code}: {msg[:400]}")
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt < retries - 1:
                    self.budget.retries += 1
                    time.sleep(2 ** attempt)
                    continue
                raise

    def _generate(self, model, body):
        r = self._post(f"{API}/{model}:generateContent", body)
        um = r.get("usageMetadata", {})
        self.budget.charge(model, um.get("promptTokenCount", 0), um.get("candidatesTokenCount", 0) + um.get("thoughtsTokenCount", 0))
        self._announce("gemini", model)
        cands = r.get("candidates") or []
        if not cands:
            raise EmptyResponse(f"gemini returned no candidates: {json.dumps(r.get('promptFeedback', r))[:300]}")
        parts = (cands[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        if not text.strip():
            raise EmptyResponse(f"empty gemini response (finishReason={cands[0].get('finishReason')})")
        return text, cands[0].get("finishReason")

    def json(self, prompt, system="", tier="fast", images=(), max_out=8192, reserve=False):
        """Ask for a JSON answer. Returns the parsed object, or None offline.
        Falls back along the model chain, and asks once more if the JSON
        comes back broken (usually a MAX_TOKENS cut)."""
        if not self.enabled:
            return None
        if not self.budget.remaining_ok(reserve):
            raise BudgetExceeded(json.dumps(self.budget.report()))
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
        if env("VERIPAPER_THINKING_LEVEL"):
            body["generationConfig"]["thinkingConfig"] = {"thinkingLevel": env("VERIPAPER_THINKING_LEVEL")}

        if not self.gemini_ok():
            return self._ollama(body, tier, images, max_out)
        chain = list(dict.fromkeys([self.models[tier], *self.fallbacks]))
        key = hashlib.sha256((chain[0] + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:32]
        cf = self.cache / f"{key}.json"
        hit = self._cached(cf)
        if hit is not None:
            return hit

        last = None
        for i, model in enumerate(chain * 2):
            if i == len(chain):
                # whole chain rate limited: that's not an outage, wait once and go again
                if not isinstance(last, RateLimited):
                    break
                time.sleep(env_num("VERIPAPER_RATE_LIMIT_WAIT_SECS", 45))
            try:
                text, finish = self._generate(model, body)
            except ModelUnavailable as e:
                last = e
                self.budget.fallbacks += 1
                continue
            except EmptyResponse as e:
                # gemini 3 sometimes tries a native function call (MALFORMED_FUNCTION_CALL)
                # or stops on safety; nudge once, then move down the chain
                nudge = dict(body, contents=body["contents"] + [{"role": "user", "parts": [{"text": "Reply with ONE plain JSON object as text. No native function calls."}]}])
                try:
                    text, finish = self._generate(model, nudge)
                except (EmptyResponse, ModelUnavailable) as e2:
                    last = e2
                    self.budget.fallbacks += 1
                    continue
            try:
                out = _parse_json(text)
            except (json.JSONDecodeError, ValueError):
                # one repair pass: bigger output window + an explicit nudge
                fix = dict(body, generationConfig=dict(body["generationConfig"], maxOutputTokens=max_out * 2))
                fix["contents"] = body["contents"] + [{"role": "model", "parts": [{"text": text[-4000:]}]},
                                                      {"role": "user", "parts": [{"text": "That JSON was invalid or cut off. Return the complete answer again as ONE valid, shorter JSON object."}]}]
                text, finish = self._generate(model, fix)
                out = _parse_json(text)
            if not isinstance(out, dict):
                out = {"items": out}
            cf.write_text(json.dumps({"_by": model, "out": out}))
            return out
        if not isinstance(last, RateLimited):
            _mark_gemini_down(last)
        if self.ollama_ok():
            return self._ollama(body, tier, images, max_out)
        raise RuntimeError(f"no gemini model available ({', '.join(chain)}): {last}")

    def _cached(self, cf):
        """Cached answers keep the model that produced them, so provenance
        stays honest on a re-run."""
        if not cf.exists():
            return None
        d = json.loads(cf.read_text())
        by, out = (d["_by"], d["out"]) if isinstance(d, dict) and "_by" in d else ("unknown (legacy cache)", d)
        self.budget.cache_hits += 1
        self.budget.cached(by)
        if by.startswith("ollama:"):
            self.budget.local = True
        return out

    def _announce(self, provider, model):
        # one event per switch, so the UI timeline says who answered
        key = f"{provider}:{model}"
        if key != self._last_provider and self.log:
            self._last_provider = key
            self.log.emit("llm", "provider", provider=provider, model=model,
                          msg=f"{'Google Gemini' if provider == 'gemini' else 'Ollama (local)'} · {model}")

    # ---- providers ----
    def gemini_ok(self):
        return bool(self.key) and env("VERIPAPER_LLM_PROVIDER", "gemini") == "gemini" and time.time() >= _STATE["gemini_down_until"]

    def ollama_ok(self):
        return env("VERIPAPER_LLM_FALLBACK", "ollama") == "ollama" and ollama_available()

    def _ollama(self, body, tier, images, max_out):
        """Same JSON contract on a local Ollama model. Free, slower, weaker:
        the citation verifier still throws out any quote it can't find."""
        model = env("VERIPAPER_OLLAMA_MODEL_VISION", "qwen3-vl:2b") if images else \
            env(f"VERIPAPER_OLLAMA_MODEL_{'REASONING' if tier == 'reasoning' else 'FAST'}",
                "qwen2.5:7b" if tier == "reasoning" else "qwen2.5:3b")
        model = _installed(model, tier)
        msgs = []
        if body.get("systemInstruction"):
            msgs.append({"role": "system", "content": body["systemInstruction"]["parts"][0]["text"]})
        for c in body["contents"]:
            m = {"role": "assistant" if c["role"] == "model" else "user",
                 "content": "".join(p.get("text", "") for p in c["parts"])}
            imgs = [p["inline_data"]["data"] for p in c["parts"] if "inline_data" in p]
            if imgs:
                m["images"] = imgs
            msgs.append(m)
        cap = env_num("VERIPAPER_OLLAMA_MAX_PROMPT_CHARS", 14000)
        if len(msgs[-1]["content"]) > cap:  # local models on CPU: keep head and tail, drop the middle
            c = msgs[-1]["content"]
            msgs[-1]["content"] = c[: cap * 2 // 3] + "\n…[middle trimmed for the local model]…\n" + c[-cap // 3 :]
        msgs[-1]["content"] += "\n\nAnswer with ONE valid JSON object only."
        req = {"model": model, "messages": msgs, "format": "json", "stream": False,
               "options": {"temperature": self.temperature, "num_predict": max_out, "num_ctx": env_num("VERIPAPER_OLLAMA_NUM_CTX", 8192)}}
        key = hashlib.sha256(("ollama:" + json.dumps(req, sort_keys=True)).encode()).hexdigest()[:32]
        cf = self.cache / f"{key}.json"
        hit = self._cached(cf)
        if hit is not None:
            return hit
        self.budget.local = True
        url = env("VERIPAPER_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/chat"
        last = None
        for attempt in range(3):
            try:
                with _OLLAMA_GATE, urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(req).encode(),
                        headers={"Content-Type": "application/json"}), timeout=env_num("VERIPAPER_OLLAMA_TIMEOUT_SECS", 900)) as r:
                    res = json.loads(r.read())
                self.budget.charge("ollama:" + model, res.get("prompt_eval_count", 0), res.get("eval_count", 0))
                self._announce("ollama", model)
                out = _parse_json(res["message"]["content"])
                if not isinstance(out, dict):
                    out = {"items": out}
                cf.write_text(json.dumps({"_by": "ollama:" + model, "out": out}))
                return out
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, KeyError) as e:
                last = e
                self.budget.retries += 1
                if isinstance(e, urllib.error.URLError) and "refused" in str(e):
                    with _STATE_LOCK:
                        _STATE["ollama_models"] = None  # re-probe next time
                    break
        raise RuntimeError(f"ollama ({model}) failed: {last}")

    def embed(self, texts):
        """Batch embeddings, or None offline (the core keeps its hash vectors)."""
        if not self.enabled or not texts:
            return None
        model = env("VERIPAPER_MODEL_EMBED", "gemini-embedding-001")
        out = []
        for i in range(0, len(texts), 100):
            batch = texts[i : i + 100]
            body = {"requests": [{"model": f"models/{model}", "content": {"parts": [{"text": t[:8000]}]}} for t in batch]}
            r = self._post(f"{API}/{model}:batchEmbedContents", body)
            out.extend(e["values"] for e in r["embeddings"])
        return out


_OLLAMA_GATE = threading.BoundedSemaphore(max(1, env_num("VERIPAPER_OLLAMA_CONCURRENCY", 1)))
_STATE = {"gemini_down_until": 0.0, "ollama": None, "ollama_models": None}
_STATE_LOCK = threading.Lock()


def _mark_gemini_down(err):
    # every model in the chain refused (no credits, bad key, quota): stop
    # paying the retry latency on every call and go local for a while
    with _STATE_LOCK:
        _STATE["gemini_down_until"] = time.time() + env_num("VERIPAPER_GEMINI_RETRY_AFTER_SECS", 600)
    print(f"  [llm] gemini unavailable, using local fallback: {str(err)[:160]}", flush=True)


def ollama_models():
    with _STATE_LOCK:
        if _STATE["ollama_models"] is None:
            try:
                url = env("VERIPAPER_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/tags"
                with urllib.request.urlopen(url, timeout=3) as r:
                    _STATE["ollama_models"] = [m["name"] for m in json.loads(r.read()).get("models", [])]
            except Exception:
                _STATE["ollama_models"] = []
        return _STATE["ollama_models"]


def ollama_available():
    return bool(ollama_models())


def _installed(model, tier="reasoning"):
    """Configured model if pulled; else the closest installed chat model."""
    have = ollama_models()
    if model in have or f"{model}:latest" in have:
        return model
    big = ("qwen2.5:7b", "qwen3:8b", "qwen2.5-coder:7b", "llama3.1:8b", "mistral:7b")
    small = ("qwen2.5:3b", "llama3.2:3b", "phi3:latest", "qwen2.5:1.5b", "llama3.2:1b")
    for pref in (big + small if tier == "reasoning" else small + big):
        if pref in have:
            return pref
    return next((m for m in have if "embed" not in m), model)


def _retry_delay(msg, attempt):
    # google puts the suggested wait in error.details[].retryDelay ("17s")
    m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', msg)
    if m:
        return min(float(m.group(1)) + 1, 90)
    return min(2 ** attempt + random.random(), 60)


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


def status(probe=True):
    """What the next run would use. With probe=True Gemini gets a 1-token
    call, the only reliable way to know the key still has credits."""
    key = env("GEMINI_API_KEY")
    prov = env("VERIPAPER_LLM_PROVIDER", "gemini")
    g = {"configured": bool(key) and prov == "gemini", "reasoning": env("VERIPAPER_MODEL_REASONING", "gemini-3.8-flash"),
         "fast": env("VERIPAPER_MODEL_FAST", "gemini-3.5-flash-lite"), "ok": False, "error": None}
    if g["configured"] and probe:
        body = json.dumps({"contents": [{"parts": [{"text": "ok"}]}], "generationConfig": {"maxOutputTokens": 1}}).encode()
        for m in (g["fast"], g["reasoning"]):
            try:
                req = urllib.request.Request(f"{API}/{m}:generateContent", data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key})
                urllib.request.urlopen(req, timeout=20).read()
                g["ok"] = True
                g["error"] = None
                break
            except urllib.error.HTTPError as e:
                msg = e.read()[:600].decode(errors="replace")
                g["error"] = f"{e.code}: " + (re.search(r'"message":\s*"([^"]+)', msg).group(1) if '"message"' in msg else msg)[:200]
            except Exception as e:
                g["error"] = str(e)[:200]
    have = ollama_models()
    o = {"enabled": env("VERIPAPER_LLM_FALLBACK", "ollama") == "ollama" or prov == "ollama", "ok": bool(have),
         "installed": [m for m in have if "embed" not in m],
         "reasoning": _installed(env("VERIPAPER_OLLAMA_MODEL_REASONING", "qwen2.5:7b"), "reasoning") if have else None,
         "fast": _installed(env("VERIPAPER_OLLAMA_MODEL_FAST", "qwen2.5:3b"), "fast") if have else None,
         "url": env("VERIPAPER_OLLAMA_URL", "http://127.0.0.1:11434")}
    if prov == "offline":
        active = "offline"
    elif g["configured"] and g["ok"]:
        active = "gemini"
    elif o["enabled"] and o["ok"]:
        active = "ollama"
    else:
        active = "offline"
    return {"active": active, "provider_setting": prov, "gemini": g, "ollama": o}
