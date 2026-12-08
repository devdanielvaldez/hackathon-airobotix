# HelixReview — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# PubMed / NCBI E-utilities and OpenAlex. Used to find replications, errata,
# retractions, and other papers that share the same cohort or dataset.
# Responses are cached on disk; keys come from the env.

import hashlib
import json
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from ..config import env

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
OPENALEX = "https://api.openalex.org"
UA = env("HELIX_WEB_USER_AGENT", "HelixReview/0.1 (+mailto:hello@daniel-valdez.com)")


class Literature:
    def __init__(self, cache_dir):
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self._last = 0.0

    def _get(self, url, params, raw=False):
        qs = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
        full = f"{url}?{qs}"
        key = hashlib.sha256(full.encode()).hexdigest()[:24]
        cf = self.cache / f"{key}.{'xml' if raw else 'json'}"
        if cf.exists():
            txt = cf.read_text()
            return txt if raw else json.loads(txt)
        # NCBI allows 10 req/s with a key, 3 without. stay under it.
        gap = 0.12 if env("NCBI_API_KEY") else 0.35
        wait = gap - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        req = urllib.request.Request(full, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            txt = r.read().decode("utf-8", "replace")
        cf.write_text(txt)
        return txt if raw else json.loads(txt)

    # ---- NCBI ----
    def _ncbi(self, extra):
        return {"api_key": env("NCBI_API_KEY"), "email": env("NCBI_EMAIL"), "tool": "helixreview", **extra}

    def pubmed_search(self, query, n=10):
        r = self._get(f"{EUTILS}/esearch.fcgi", self._ncbi({"db": "pubmed", "term": query, "retmax": n, "retmode": "json"}))
        ids = r.get("esearchresult", {}).get("idlist", [])
        return self.pubmed_summary(ids) if ids else []

    def pubmed_summary(self, pmids):
        r = self._get(f"{EUTILS}/esummary.fcgi", self._ncbi({"db": "pubmed", "id": ",".join(pmids), "retmode": "json"}))
        res = r.get("result", {})
        out = []
        for pid in res.get("uids", []):
            d = res[pid]
            out.append({
                "pmid": pid,
                "title": d.get("title"),
                "journal": d.get("fulljournalname"),
                "year": (d.get("pubdate") or "")[:4],
                "doi": next((a["value"] for a in d.get("articleids", []) if a.get("idtype") == "doi"), None),
                "pubtypes": d.get("pubtype", []),
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pid}/",
            })
        return out

    def pubmed_abstract(self, pmid):
        xml = self._get(f"{EUTILS}/efetch.fcgi", self._ncbi({"db": "pubmed", "id": pmid, "retmode": "xml"}), raw=True)
        root = ET.fromstring(xml)
        parts = [("".join(e.itertext())).strip() for e in root.iter("AbstractText")]
        comments = [{"type": c.get("RefType"), "ref": "".join(c.itertext()).strip()} for c in root.iter("CommentsCorrections")]
        # errata / retractions / comments show up as CommentsCorrections
        flagged = [c for c in comments if c["type"] in ("ErratumIn", "RetractionIn", "ExpressionOfConcernIn", "CommentIn", "UpdateIn")]
        return {"pmid": pmid, "abstract": "\n".join(parts), "notices": flagged, "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"}

    def find_by_doi(self, doi):
        res = self.pubmed_search(f"{doi}[doi]", n=1)
        return res[0] if res else None

    def gene(self, symbol, organism="human"):
        r = self._get(f"{EUTILS}/esearch.fcgi", self._ncbi({"db": "gene", "term": f"{symbol}[sym] AND {organism}[orgn]", "retmode": "json"}))
        ids = r.get("esearchresult", {}).get("idlist", [])[:1]
        if not ids:
            return None
        s = self._get(f"{EUTILS}/esummary.fcgi", self._ncbi({"db": "gene", "id": ids[0], "retmode": "json"}))["result"][ids[0]]
        return {"gene_id": ids[0], "symbol": s.get("name"), "description": s.get("description"), "summary": s.get("summary"),
                "chromosome": s.get("chromosome"), "url": f"https://www.ncbi.nlm.nih.gov/gene/{ids[0]}"}

    # ---- OpenAlex ----
    def _oa(self, extra):
        return {"api_key": env("OPENALEX_API_KEY"), "mailto": env("NCBI_EMAIL"), **extra}

    @staticmethod
    def _slim(w):
        return {
            "id": w.get("id"),
            "doi": w.get("doi"),
            "title": w.get("display_name"),
            "year": w.get("publication_year"),
            "cited_by": w.get("cited_by_count"),
            "is_retracted": w.get("is_retracted"),
            "type": w.get("type"),
            "venue": ((w.get("primary_location") or {}).get("source") or {}).get("display_name"),
        }

    def openalex_work(self, doi):
        doi = doi.replace("https://doi.org/", "")
        try:
            return self._slim(self._get(f"{OPENALEX}/works/doi:{doi}", self._oa({})))
        except Exception:
            return None

    def openalex_search(self, query, n=10, filt=None):
        r = self._get(f"{OPENALEX}/works", self._oa({"search": query, "per-page": n, "filter": filt}))
        return [self._slim(w) for w in r.get("results", [])]

    def openalex_citing(self, work_id, query=None, n=10):
        """Papers citing this one; with a query, e.g. 'replication' or 'failed to replicate'."""
        wid = work_id.rsplit("/", 1)[-1]
        r = self._get(f"{OPENALEX}/works", self._oa({"filter": f"cites:{wid}", "search": query, "per-page": n, "sort": "cited_by_count:desc"}))
        return [self._slim(w) for w in r.get("results", [])]
