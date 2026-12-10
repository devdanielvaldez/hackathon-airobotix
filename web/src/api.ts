// Thin client for the rust api (core/src/server.rs).

export type Project = {
  id: string; name: string; description: string; instructions: string; created: string; status: string;
  papers?: { paper_id: string; ingested: boolean; dossier: boolean; inventory: any }[];
};
export type Evidence = {
  file: string; page?: number | null; section?: string | null; label?: string | null;
  row_start?: number | null; row_end?: number | null; line_start?: number | null; line_end?: number | null;
  quote: string; verified?: string;
};
export type Assessment = { agent: string; verdict: string; confidence: string; rationale: string; reproduction?: string | null; worker_id?: string | null; evidence: Evidence[] };
export type Claim = {
  id: number; text: string; file?: string; page?: number; section?: string; verdict: string; confidence: string;
  agents_disagree?: boolean; assessments: Assessment[]; challenge?: { issue: string; before: string } | null;
  related_checks?: { status: string; detail: string; evidence: Evidence[] }[];
  certainty?: { level: string; reasons: string[] };
};
export type Check = { item: string; status: string; detail: string; worker_id?: string | null; evidence: Evidence[]; agent?: string };
export type Dossier = {
  paper_id: string; title: string; doi?: string; field?: string; summary: string; claims: Claim[];
  data_code_checks: Check[]; problems: { type: string; description: string; evidence: Evidence[]; agent?: string }[];
  questions: string[]; recommendation: string; confidence: string; recommendation_rationale: string;
  skeptic?: { claim_id: number; before: string; after: string; issue: string }[];
  study_type?: string; appraisal_score?: number | null;
  appraisal?: { guideline: string; scope: string; offline?: boolean;
    items: { item: string; status: string; note: string; evidence: Evidence[] }[];
    risk_of_bias: { domain: string; judgement: string; rationale: string; evidence: Evidence[] }[];
    threats_to_validity: string[] };
  reproducibility?: { status: string; verified: number; failed: number; not_run: number; sandbox_runs: number; agent_reproductions: number };
  provenance?: { provider: string; configured: string; models: Record<string, { calls: number; tokens_in: number; tokens_out: number }>;
    calls: number; cache_hits: number; retries: number; fallbacks: number; tokens_in: number; tokens_out: number; usd: number;
    seconds: number; date: string; software: string; limitations: string[];
    estimate?: { usd: number; tokens_in: number; tokens_out: number; minutes: number; basis: string } };
  run: { model: string; seconds: number; citations: Record<string, number>; budget: { usd: number; calls: number; tokens_in: number; tokens_out: number; local_fallback?: boolean } };
};
export type LlmStatus = {
  active: "gemini" | "ollama" | "offline"; provider_setting: string;
  gemini: { configured: boolean; ok: boolean; reasoning: string; fast: string; error: string | null };
  ollama: { enabled: boolean; ok: boolean; installed: string[]; reasoning: string | null; fast: string | null; url: string };
};
export type Ev = { ts: string; actor: string; kind: string; data: Record<string, any> };

async function j<T>(r: Promise<Response>): Promise<T> {
  const res = await r;
  if (!res.ok) throw new Error((await res.text()) || res.statusText);
  return res.json();
}

const P = (id: string) => `/api/projects/${encodeURIComponent(id)}`;

export const api = {
  llm: () => j<LlmStatus>(fetch("/api/llm/status")),
  health: () => j<{ ok: boolean }>(fetch("/api/health")),
  projects: () => j<Project[]>(fetch("/api/projects")),
  project: (id: string) => j<Project>(fetch(P(id))),
  create: (b: { name: string; description: string; instructions: string }) =>
    j<Project>(fetch("/api/projects", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) })),
  update: (id: string, b: Partial<Project>) =>
    j<Project>(fetch(P(id), { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) })),
  importFolder: (id: string, path: string) =>
    j<{ papers: string[] }>(fetch(`${P(id)}/import`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path }) })),
  upload: (id: string, paper: string, subdir: string, description: string, files: File[]) => {
    const fd = new FormData();
    fd.append("paper", paper);
    fd.append("subdir", subdir);
    fd.append("description", description);
    files.forEach((f) => fd.append("file", f));
    return j<{ saved: string[] }>(fetch(`${P(id)}/upload`, { method: "POST", body: fd }));
  },
  files: (id: string) => j<{ path: string; bytes: number }[]>(fetch(`${P(id)}/files`)),
  fileUrl: (id: string, path: string) => `${P(id)}/file?path=${encodeURIComponent(path)}`,
  text: async (id: string, path: string) => {
    const r = await fetch(`${P(id)}/file?path=${encodeURIComponent(path)}`);
    return r.ok ? r.text() : null;
  },
  ingest: (id: string) => j<any[]>(fetch(`${P(id)}/ingest`, { method: "POST" })),
  run: (id: string) => j<{ started: boolean }>(fetch(`${P(id)}/run`, { method: "POST" })),
  search: (id: string, paper: string, q: string) =>
    j<any[]>(fetch(`${P(id)}/search?paper=${encodeURIComponent(paper)}&q=${encodeURIComponent(q)}&k=10`)),
  events: (id: string) => new EventSource(`${P(id)}/events`),
};
