import { useEffect, useMemo, useState } from "react";
import { Bot, Check, ChevronRight, Cloud, Cpu, FileText, Loader2, Pause, Play, Scale, ShieldCheck, X } from "lucide-react";
import { Ev } from "./api";
import { Badge, Empty } from "./ui";
import { JsonTree, useViewer } from "./viewer";

// Live, clickable picture of a run, rebuilt from events.jsonl:
// paper → stages → agents (with the tool each one is using right now) →
// verification → skeptic → dossier. Click an agent for its transcript, click
// any event to inspect it.

type Agent = { name: string; status: "working" | "done" | "incomplete"; tools: number; workers: number; current?: string; currentArgs?: any; lastTs: string; focus?: string; history: Ev[] };
type Paper = { id: string; stage: number; claims: number; agents: Map<string, Agent>; provider?: { provider: string; model: string }; verdict?: string; citations?: any; skeptic?: string; appraisal?: string; started: string; done?: string };

const STAGES = ["Ingesta", "Chequeos deterministas", "Claims", "Plan", "Agentes", "Metodología", "Verificación de citas", "Escéptico", "Dossier"];

function build(events: Ev[]) {
  const papers = new Map<string, Paper>();
  let cur: Paper | null = null;
  for (const e of events) {
    if (e.kind === "run.started") { papers.clear(); cur = null; }
    if (e.actor === "orchestrator" && e.kind === "start") {
      cur = { id: e.data.msg, stage: 1, claims: 0, agents: new Map(), started: e.ts };
      papers.set(cur.id, cur);
      continue;
    }
    if (!cur) continue;
    const p = cur;
    const k = e.kind;
    if (e.actor === "statcheck") p.stage = Math.max(p.stage, 2);
    if (k === "claims") { p.stage = Math.max(p.stage, 3); p.claims = (e.data.claims ?? []).length; }
    if (k === "plan") p.stage = Math.max(p.stage, 4);
    if (k === "provider") p.provider = { provider: e.data.provider, model: e.data.model };
    if (k === "agent.start") {
      p.stage = Math.max(p.stage, 4);
      p.agents.set(e.actor, { name: e.actor, status: "working", tools: 0, workers: 0, lastTs: e.ts, focus: e.data.msg, history: [e] });
    }
    const a = p.agents.get(e.actor);
    if (a && k !== "agent.start") {
      a.history.push(e); a.lastTs = e.ts;
      if (k === "tool") { a.tools++; a.current = e.data.tool; a.currentArgs = e.data.args; }
      if (k === "worker") a.workers++;
      if (k === "agent.done") { a.status = "done"; a.current = undefined; }
      if (k === "agent.incomplete" || k === "budget") { a.status = "incomplete"; a.current = undefined; }
    }
    if (e.actor === "appraisal") { p.stage = Math.max(p.stage, 5); p.appraisal = e.data.msg; }
    if (k === "citations") { p.stage = Math.max(p.stage, 6); p.citations = e.data; }
    if (e.actor === "skeptic") { p.stage = Math.max(p.stage, 7); p.skeptic = e.data.msg; }
    if (k === "dossier") { p.stage = 9; p.verdict = e.data.msg; p.done = e.ts; }
  }
  return [...papers.values()];
}

export function LiveFlow({ events, running }: { events: Ev[]; running: boolean }) {
  const [paused, setPaused] = useState(false);
  const [frozen, setFrozen] = useState<Ev[]>(events);
  useEffect(() => { if (!paused) setFrozen(events); }, [events, paused]);
  const papers = useMemo(() => {
    const ps = build(frozen);
    // nothing running: an agent still "working" was interrupted, not alive
    if (!running) ps.forEach((p) => p.agents.forEach((a) => { if (a.status === "working") { a.status = "incomplete"; a.current = undefined; } }));
    return ps;
  }, [frozen, running]);
  const [sel, setSel] = useState<string | null>(null);
  const paper = papers.find((p) => p.id === sel) ?? papers[papers.length - 1];
  const [inspect, setInspect] = useState<Ev | null>(null);
  const open = useViewer();
  const recent = useMemo(() => frozen.slice(-60).reverse(), [frozen]);

  if (!papers.length) return <Empty icon={<Bot className="h-8 w-8" />}>Inicia una revisión: aquí verás cada etapa, cada agente y cada herramienta en tiempo real.</Empty>;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        {papers.map((p) => (
          <button key={p.id} onClick={() => setSel(p.id)}
            className={`flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium transition ${p.id === paper?.id ? "bg-slate-900 text-white" : "border border-slate-200 bg-white text-slate-600 hover:border-slate-300"}`}>
            {p.done ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Loader2 className="h-3.5 w-3.5 animate-spin" />} {p.id}
          </button>
        ))}
        <button onClick={() => setPaused((x) => !x)} className="btn-ghost ml-auto px-2.5 py-1 text-xs" title="Congelar la vista para inspeccionarla">
          {paused ? <><Play className="h-3.5 w-3.5" /> Reanudar</> : <><Pause className="h-3.5 w-3.5" /> Pausar vista</>}
        </button>
      </div>

      {paper && (
        <>
          {/* stage rail */}
          <div className="card fade-up px-5 py-4">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-slate-700">{paper.id}</span>
              <span className="flex items-center gap-2 text-slate-500">
                {paper.provider && <>{paper.provider.provider === "gemini" ? <Cloud className="h-3.5 w-3.5 text-indigo-500" /> : <Cpu className="h-3.5 w-3.5 text-amber-600" />}<span className="font-mono">{paper.provider.model}</span></>}
              </span>
            </div>
            <ol className="mt-4 grid grid-cols-3 gap-2 sm:grid-cols-9">
              {STAGES.map((s, i) => {
                const done = i < paper.stage, now = i === paper.stage && !paper.done && running;
                return (
                  <li key={s} className="min-w-0">
                    <div className={`h-1.5 rounded-full transition-colors ${done ? "bg-indigo-500" : now ? "animate-pulse bg-indigo-300" : "bg-slate-100"}`} />
                    <div className={`mt-1.5 truncate text-[11px] ${done || now ? "text-slate-700" : "text-slate-400"}`} title={s}>{s}</div>
                  </li>
                );
              })}
            </ol>
          </div>

          {/* flow: orchestrator → agents → checks → dossier */}
          <div className="grid items-stretch gap-3 lg:grid-cols-[200px_24px_1fr_24px_220px]">
            <Node title="Orquestador" icon={<Bot className="h-4 w-4" />} active={paper.stage <= 4 && !paper.done}>
              <div className="text-xs text-slate-500">{paper.claims ? `${paper.claims} claims extraídos` : "leyendo el paper…"}</div>
              <div className="mt-1 text-xs text-slate-500">{paper.agents.size} especialistas creados</div>
            </Node>
            <Arrow />
            <div className="card fade-up p-4">
              <div className="label mb-3">Especialistas</div>
              {!paper.agents.size ? <div className="text-xs text-slate-400">Planificando…</div> : (
                <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                  {[...paper.agents.values()].map((a) => (
                    <button key={a.name} onClick={() => open(`runs/${paper.id}/agents/${a.name}.jsonl`)}
                      className={`group rounded-xl border p-3 text-left transition hover:-translate-y-px hover:shadow-md ${a.status === "working" ? "border-indigo-200 bg-indigo-50/40" : a.status === "done" ? "border-emerald-200 bg-white" : "border-rose-200 bg-rose-50/40"}`}>
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-sm font-medium text-slate-800">{a.name}</span>
                        {a.status === "working" ? <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-indigo-500" /> : a.status === "done" ? <Check className="h-3.5 w-3.5 shrink-0 text-emerald-600" /> : <X className="h-3.5 w-3.5 shrink-0 text-rose-500" />}
                      </div>
                      <div className="mt-1 line-clamp-2 text-[11px] text-slate-500">{a.focus}</div>
                      <div className="mt-2 flex items-center justify-between text-[11px]">
                        {a.current ? <span className="truncate font-mono text-indigo-700">▸ {a.current}()</span> : <span className="text-slate-400">{a.status === "done" ? "informe entregado" : a.status === "incomplete" ? "interrumpido" : "pensando…"}</span>}
                        <span className="shrink-0 tabular-nums text-slate-400">{a.tools} herr · {a.workers} wk</span>
                      </div>
                      <div className="mt-1 hidden items-center gap-1 text-[11px] text-indigo-600 group-hover:flex">ver transcripción <ChevronRight className="h-3 w-3" /></div>
                    </button>
                  ))}
                </div>
              )}
            </div>
            <Arrow />
            <div className="flex flex-col gap-3">
              <Node title="Verificador de citas" icon={<ShieldCheck className="h-4 w-4" />} active={paper.stage === 6} done={paper.stage > 6}>
                <div className="text-xs text-slate-500">{paper.citations ? `${paper.citations.checked} revisadas · ${paper.citations.rejected} rechazadas` : "esperando hallazgos"}</div>
              </Node>
              <Node title="Escéptico" icon={<Scale className="h-4 w-4" />} active={paper.stage === 7} done={paper.stage > 7}>
                <div className="text-xs text-slate-500">{paper.skeptic ?? "esperando veredictos"}</div>
              </Node>
              <Node title="Dossier" icon={<FileText className="h-4 w-4" />} done={!!paper.done} onClick={paper.done ? () => open(`runs/${paper.id}/dossier.md`) : undefined}>
                <div className="text-xs text-slate-500">{paper.verdict ?? "pendiente"}</div>
              </Node>
            </div>
          </div>
        </>
      )}

      {/* event stream + inspector */}
      <div className="grid gap-5 lg:grid-cols-5">
        <div className="card fade-up overflow-hidden lg:col-span-3">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5"><span className="label">Eventos recientes</span>{paused && <Badge tone="amber">vista pausada</Badge>}</div>
          <ul className="scroll-thin max-h-[380px] divide-y divide-slate-50 overflow-auto">
            {recent.map((e, i) => (
              <li key={i}>
                <button onClick={() => setInspect(e)} className={`grid w-full grid-cols-[64px_140px_1fr] gap-2 px-4 py-1.5 text-left text-xs transition hover:bg-slate-50 ${inspect === e ? "bg-indigo-50/60" : ""}`}>
                  <span className="font-mono text-slate-400">{e.ts.slice(11, 19)}</span>
                  <span className="truncate font-medium text-slate-700">{e.actor}</span>
                  <span className="truncate text-slate-500"><span className="text-slate-800">{e.kind}</span> {e.data?.msg ?? e.data?.tool ?? ""}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div className="card fade-up lg:col-span-2">
          <div className="border-b border-slate-100 px-4 py-2.5"><span className="label">Inspector</span></div>
          <div className="scroll-thin max-h-[380px] overflow-auto p-4">
            {inspect ? <><div className="mb-2 text-xs text-slate-500">{inspect.ts}</div><JsonTree value={inspect} depth={0} open /></> : <div className="text-xs text-slate-400">Haz clic en un evento para ver todos sus datos.</div>}
          </div>
        </div>
      </div>
    </div>
  );
}

function Node({ title, icon, children, active, done, onClick }: { title: string; icon: React.ReactNode; children: React.ReactNode; active?: boolean; done?: boolean; onClick?: () => void }) {
  return (
    <div onClick={onClick} className={`card fade-up relative p-4 ${onClick ? "cursor-pointer hover:shadow-md" : ""} ${active ? "ring-2 ring-indigo-300" : ""}`}>
      <div className="flex items-center gap-2 text-sm font-medium text-slate-800">
        <span className={`flex h-7 w-7 items-center justify-center rounded-lg ${done ? "bg-emerald-50 text-emerald-600" : active ? "bg-indigo-50 text-indigo-600" : "bg-slate-100 text-slate-500"}`}>{icon}</span>
        {title}
        {active && <span className="ml-auto h-2 w-2 animate-pulse rounded-full bg-indigo-500" />}
      </div>
      <div className="mt-2">{children}</div>
    </div>
  );
}

function Arrow() {
  return <div className="hidden items-center justify-center text-slate-300 lg:flex"><ChevronRight className="h-5 w-5" /></div>;
}
