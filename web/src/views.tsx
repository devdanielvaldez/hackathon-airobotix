import { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, Cloud, Bot, CheckCircle2, ClipboardList, Cpu, Database, FileSearch, FileText, FolderInput, Gauge, Loader2, Microscope, Play, Scale, Search as SearchIcon, ShieldAlert, Upload, XCircle } from "lucide-react";
import { api, Dossier, Ev, Project } from "./api";
import { LiveFlow } from "./live";
import { useViewer } from "./viewer";
import { Badge, Card, Certainty, Cite, Donut, Empty, Kpi, Meter, RobBadge, Stack, VERDICT_COLORS } from "./ui";

// ---------- shared hooks ----------

/** Live event stream of a project (the backlog arrives first). */
export function useEvents(id: string) {
  const [events, setEvents] = useState<Ev[]>([]);
  useEffect(() => {
    setEvents([]);
    const es = api.events(id);
    es.onmessage = (m) => {
      try {
        const ev = JSON.parse(m.data);
        setEvents((xs) => (xs.length > 4000 ? [...xs.slice(-3000), ev] : [...xs, ev]));
      } catch { /* partial line */ }
    };
    return () => es.close();
  }, [id]);
  return events;
}

export function runState(events: Ev[]) {
  let running = false;
  for (const e of events) {
    if (e.kind === "run.started") running = true;
    if (e.kind === "project.done") running = false;
  }
  return running;
}

export function lastProvider(events: Ev[]): { provider: string; model: string } | null {
  for (let i = events.length - 1; i >= 0; i--) {
    if (events[i].kind === "run.started") return null;
    if (events[i].kind === "provider") return { provider: events[i].data.provider, model: events[i].data.model };
  }
  return null;
}

export function useDossiers(p: Project | null, refreshKey: unknown) {
  const [ds, setDs] = useState<Dossier[]>([]);
  useEffect(() => {
    if (!p) return;
    const ids = (p.papers ?? []).filter((x) => x.dossier).map((x) => x.paper_id);
    Promise.all(ids.map((pid) => api.text(p.id, `runs/${pid}/dossier.json`))).then((txts) =>
      setDs(txts.flatMap((t) => { try { return t ? [JSON.parse(t) as Dossier] : []; } catch { return []; } })),
    );
  }, [p, refreshKey]);
  return ds;
}

const verdictParts = (claims: { verdict: string }[]) =>
  (Object.keys(VERDICT_COLORS) as (keyof typeof VERDICT_COLORS)[]).map((k) => ({ name: k, color: VERDICT_COLORS[k], value: claims.filter((c) => c.verdict === k).length }));

const providerOf = (d: Dossier) => d.provenance?.provider ?? d.run?.model ?? "—";
const ProviderTag = ({ text }: { text: string }) =>
  /gemini/i.test(text) && /ollama/i.test(text) ? <Badge tone="violet">Gemini + Ollama</Badge>
    : /gemini/i.test(text) ? <Badge tone="indigo"><Cloud className="h-3 w-3" /> Gemini</Badge>
    : /ollama/i.test(text) ? <Badge tone="amber"><Cpu className="h-3 w-3" /> Ollama</Badge>
    : <Badge tone="slate">offline</Badge>;

// ---------- overview ----------

export function Overview({ p, events, dossiers, onChanged, go }: { p: Project; events: Ev[]; dossiers: Dossier[]; onChanged: () => void; go: (v: string, paper?: string) => void }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const running = runState(events);
  const papers = p.papers ?? [];
  const claims = dossiers.flatMap((d) => d.claims);
  const parts = verdictParts(claims);
  const usd = dossiers.reduce((a, d) => a + (d.provenance?.usd ?? d.run?.budget?.usd ?? 0), 0);
  const est = dossiers.reduce((a, d) => a + (d.provenance?.estimate?.usd ?? 0), 0);
  const estMin = dossiers.reduce((a, d) => a + (d.provenance?.estimate?.minutes ?? 0), 0);
  const secs = dossiers.reduce((a, d) => a + (d.run?.seconds ?? 0), 0);
  const cites = dossiers.reduce((a, d) => a + (d.run?.citations?.checked ?? 0), 0);
  const rejected = dossiers.reduce((a, d) => a + (d.run?.citations?.rejected ?? 0), 0);
  const scores = dossiers.map((d) => d.appraisal_score).filter((x): x is number => typeof x === "number");
  const steps = ["Ingesta", "Claims", "Agentes", "Verificación", "Escéptico", "Dossier"];
  const kinds = new Set(events.map((e) => e.kind));
  const stage = !running ? -1 : kinds.has("dossier") ? 5 : kinds.has("done") && events.some((e) => e.actor === "skeptic") ? 4 : kinds.has("citations") ? 3 : kinds.has("agent.start") ? 2 : kinds.has("claims") ? 1 : 0;

  async function act(kind: "ingest" | "run") {
    setBusy(kind); setMsg(null);
    try {
      if (kind === "ingest") {
        const r = await api.ingest(p.id);
        setMsg(`Ingesta lista · ${r.reduce((a, x) => a + (x.chunks ?? 0), 0)} fragmentos indexados en ${r.length} papers`);
      } else {
        await api.run(p.id);
        setMsg("Revisión iniciada. El indicador superior muestra qué modelo responde en cada momento.");
      }
      onChanged();
    } catch (e) { setMsg(String(e)); } finally { setBusy(null); }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="label">Proyecto</div>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-900">{p.name}</h1>
          {p.description && <p className="mt-1 max-w-2xl text-sm text-slate-500">{p.description}</p>}
        </div>
        <div className="flex gap-2">
          <button className="btn-ghost" disabled={!!busy || !papers.length} onClick={() => act("ingest")}>
            {busy === "ingest" ? <Loader2 className="h-4 w-4 animate-spin" /> : <FolderInput className="h-4 w-4" />} Ingerir
          </button>
          <button className="btn-primary" disabled={!!busy || running || !papers.length} onClick={() => act("run")}>
            {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />} {running ? "Revisando…" : "Iniciar revisión"}
          </button>
        </div>
      </div>
      {msg && <div className="card fade-up px-5 py-3 text-sm text-slate-600">{msg}</div>}

      {running && (
        <div className="card fade-up px-5 py-4">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500"><span>Progreso del pipeline</span><button className="text-indigo-600 hover:underline" onClick={() => go("activity")}>ver actividad →</button></div>
          <div className="mt-3 grid grid-cols-6 gap-2">
            {steps.map((s, i) => (
              <div key={s}>
                <div className={`h-1.5 rounded-full ${i < stage ? "bg-indigo-500" : i === stage ? "animate-pulse bg-indigo-300" : "bg-slate-100"}`} />
                <div className={`mt-1.5 text-[11px] ${i <= stage ? "text-slate-700" : "text-slate-400"}`}>{s}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Papers" value={papers.length} hint={`${papers.filter((x) => x.ingested).length} ingeridos · ${dossiers.length} con dossier`} icon={<FileText className="h-4 w-4" />} />
        <Kpi label="Claims evaluados" value={claims.length} accent="indigo" hint={`${parts[0].value} verified · ${parts[1].value} contradicted`} icon={<Microscope className="h-4 w-4" />} />
        <Kpi label="Citas verificadas" value={cites} accent="green" hint={`${rejected} rechazadas por el verificador`} icon={<CheckCircle2 className="h-4 w-4" />} />
        {est > 0 && usd === 0
          ? <Kpi label="Costo · tiempo" value={<>${est.toFixed(3)} <span className="text-lg font-medium text-slate-400">· ~{Math.round(estMin)} min</span></>} hint="estimado con Gemini (proyección)" icon={<Gauge className="h-4 w-4" />} />
          : <Kpi label="Costo · tiempo" value={`$${usd.toFixed(3)}`} hint={`${Math.round(secs)} s en total (estimado)`} icon={<Gauge className="h-4 w-4" />} />}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Veredictos" subtitle="Todos los claims de la colección">
          <div className="flex items-center gap-6">
            <Donut parts={parts} label={<><div className="text-2xl font-semibold tabular-nums">{claims.length}</div><div className="text-[11px] text-slate-500">claims</div></>} />
            <ul className="space-y-2 text-sm">
              {parts.map((x) => (
                <li key={x.name} className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: x.color }} /><span className="text-slate-600">{x.name}</span><span className="ml-auto pl-3 font-semibold tabular-nums">{x.value}</span></li>
              ))}
            </ul>
          </div>
          {scores.length > 0 && (
            <div className="mt-5 border-t border-slate-100 pt-4">
              <div className="flex justify-between text-xs text-slate-500"><span>Completitud metodológica media</span><span className="font-semibold text-slate-700">{Math.round(scores.reduce((a, b) => a + b, 0) / scores.length)}%</span></div>
              <div className="mt-2"><Meter value={scores.reduce((a, b) => a + b, 0) / scores.length} /></div>
            </div>
          )}
        </Card>

        <Card title="Papers" subtitle="Pulsa un paper para abrir su dossier" className="lg:col-span-2" pad={false}>
          {!papers.length ? (
            <div className="p-5"><Empty icon={<FolderInput className="h-8 w-8" />}>Sin papers todavía. <button className="text-indigo-600 underline" onClick={() => go("files")}>Importa o sube archivos</button>.</Empty></div>
          ) : (
            <ul className="divide-y divide-slate-100">
              {papers.map((x) => {
                const d = dossiers.find((d) => d.paper_id === x.paper_id);
                return (
                  <li key={x.paper_id}>
                    <button disabled={!d} onClick={() => go("dossier", x.paper_id)} className="grid w-full grid-cols-12 items-center gap-3 px-5 py-3 text-left transition enabled:hover:bg-slate-50/80">
                      <div className="col-span-5 min-w-0">
                        <div className="truncate text-sm font-medium text-slate-800">{d?.title && d.title !== x.paper_id ? d.title : x.paper_id}</div>
                        <div className="truncate font-mono text-[11px] text-slate-400">{x.paper_id}{d?.appraisal?.guideline ? ` · ${d.appraisal.guideline}` : ""}</div>
                      </div>
                      <div className="col-span-3">{d ? <Stack parts={verdictParts(d.claims)} /> : <span className="text-xs text-slate-400">{x.ingested ? "ingerido" : "pendiente"}</span>}</div>
                      <div className="col-span-2">{d && <ProviderTag text={providerOf(d)} />}</div>
                      <div className="col-span-2 text-right">{d ? <Badge>{d.recommendation}</Badge> : null}</div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      </div>

      <ProjectSettings p={p} onChanged={onChanged} />
    </div>
  );
}

function ProjectSettings({ p, onChanged }: { p: Project; onChanged: () => void }) {
  const [desc, setDesc] = useState(p.description);
  const [ins, setIns] = useState(p.instructions);
  const [saved, setSaved] = useState(false);
  useEffect(() => { setDesc(p.description); setIns(p.instructions); }, [p.id]);
  return (
    <Card title="Contexto científico" subtitle="Lo que escribas aquí orienta a los agentes">
      <div className="grid gap-4 md:grid-cols-2">
        <label className="space-y-1.5"><span className="label">Descripción / tema</span><textarea className="input h-24" value={desc} onChange={(e) => setDesc(e.target.value)} /></label>
        <label className="space-y-1.5"><span className="label">Instrucciones y preguntas</span><textarea className="input h-24" value={ins} onChange={(e) => setIns(e.target.value)} /></label>
      </div>
      <button className="btn-ghost mt-4" onClick={async () => { await api.update(p.id, { description: desc, instructions: ins }); setSaved(true); onChanged(); setTimeout(() => setSaved(false), 1500); }}>
        {saved ? "Guardado ✓" : "Guardar"}
      </button>
    </Card>
  );
}

// ---------- files ----------

export function Files({ p, onChanged }: { p: Project; onChanged: () => void }) {
  const [files, setFiles] = useState<{ path: string; bytes: number }[]>([]);
  const [path, setPath] = useState("");
  const [paper, setPaper] = useState("paper_1");
  const [subdir, setSubdir] = useState("");
  const [desc, setDesc] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const load = () => api.files(p.id).then(setFiles);
  useEffect(() => { load(); }, [p.id]);

  async function wrap(f: () => Promise<string>) {
    setBusy(true); setMsg(null);
    try { setMsg(await f()); load(); onChanged(); } catch (e) { setMsg(String(e)); } finally { setBusy(false); }
  }
  const send = (fs: File[]) => fs.length && wrap(async () => `Subidos: ${(await api.upload(p.id, paper, subdir, desc, fs)).saved.join(", ")}`);

  const sources = files.filter((f) => f.path.startsWith("files/"));
  const outputs = files.filter((f) => f.path.startsWith("runs/") && /\.(md|json)$/.test(f.path));

  return (
    <div className="space-y-6">
      <div><div className="label">Archivos</div><h1 className="mt-1 text-3xl font-semibold tracking-tight">Material del estudio</h1></div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Importar carpeta local" subtitle="Una subcarpeta por paper (paper.pdf, data/, README.md…) o una sola carpeta de paper">
          <div className="flex gap-2">
            <input className="input font-mono text-xs" placeholder="/Users/…/AI_Robotix_Hackathon_Papers" value={path} onChange={(e) => setPath(e.target.value)} />
            <button className="btn-primary shrink-0" disabled={!path || busy} onClick={() => wrap(async () => `Importados: ${(await api.importFolder(p.id, path)).papers.join(", ")}`)}>
              <FolderInput className="h-4 w-4" /> Importar
            </button>
          </div>
        </Card>
        <Card title="Subir archivos" subtitle="La descripción llega a los agentes como contexto">
          <div className="grid grid-cols-2 gap-3">
            <label className="space-y-1.5"><span className="label">Paper (carpeta)</span><input className="input" value={paper} onChange={(e) => setPaper(e.target.value)} /></label>
            <label className="space-y-1.5"><span className="label">Tipo</span>
              <select className="input" value={subdir} onChange={(e) => setSubdir(e.target.value)}>
                <option value="">Paper / raíz</option><option value="data">Datos</option><option value="supplements">Suplementos</option><option value="code">Código</option>
              </select></label>
            <label className="col-span-2 space-y-1.5"><span className="label">Descripción</span><input className="input" value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="p.ej. Tabla S2: genotipos por paciente" /></label>
          </div>
          <input ref={input} type="file" multiple className="hidden" onChange={(e) => { send(Array.from(e.target.files ?? [])); e.target.value = ""; }} />
          <button onClick={() => input.current?.click()} disabled={busy || !paper}
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); send(Array.from(e.dataTransfer.files)); }}
            className={`mt-4 flex w-full flex-col items-center gap-1 rounded-xl border-2 border-dashed py-6 text-sm transition ${drag ? "border-indigo-400 bg-indigo-50 text-indigo-700" : "border-slate-200 text-slate-500 hover:border-indigo-300 hover:bg-slate-50"}`}>
            <Upload className="h-5 w-5" /> Arrastra archivos aquí o haz clic para elegirlos
          </button>
        </Card>
      </div>
      {msg && <div className="card fade-up px-5 py-3 text-sm">{msg}</div>}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title={`Archivos fuente · ${sources.length}`}><FileList p={p} files={sources} /></Card>
        <Card title={`Salidas · ${outputs.length}`}><FileList p={p} files={outputs} /></Card>
      </div>
    </div>
  );
}

function FileList({ files }: { p: Project; files: { path: string; bytes: number }[] }) {
  const open = useViewer();
  if (!files.length) return <Empty>Nada aquí todavía.</Empty>;
  return (
    <ul className="scroll-thin max-h-96 divide-y divide-slate-100 overflow-auto">
      {files.map((f) => (
        <li key={f.path} className="flex items-center justify-between py-2">
          <button className="truncate text-left font-mono text-xs text-slate-600 hover:text-indigo-600" onClick={() => open(f.path)}>{f.path}</button>
          <span className="ml-3 shrink-0 text-[11px] tabular-nums text-slate-400">{f.bytes > 1048576 ? `${(f.bytes / 1048576).toFixed(1)} MB` : `${(f.bytes / 1024).toFixed(1)} KB`}</span>
        </li>
      ))}
    </ul>
  );
}

// ---------- activity ----------

const ACTOR_COLOR = (a: string) =>
  a === "orchestrator" ? "text-indigo-300" : a === "skeptic" ? "text-violet-300" : a === "verifier" ? "text-emerald-300" : a === "llm" ? "text-amber-300" :
  a === "appraisal" ? "text-sky-300" : a === "pipeline" || a === "server" || a === "user" ? "text-slate-400" : a === "statcheck" ? "text-teal-300" : "text-orange-300";

export function Activity({ events }: { events: Ev[] }) {
  const [tab, setTab] = useState<"live" | "log">("live");
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div><div className="label">Actividad</div><h1 className="mt-1 text-3xl font-semibold tracking-tight">Qué está pasando</h1></div>
        <div className="inline-flex rounded-xl bg-slate-100/80 p-1">
          <button onClick={() => setTab("live")} className={`tab ${tab === "live" ? "tab-active" : ""}`}>Flujo en vivo</button>
          <button onClick={() => setTab("log")} className={`tab ${tab === "log" ? "tab-active" : ""}`}>Registro completo</button>
        </div>
      </div>
      {tab === "live" ? <LiveFlow events={events} running={runState(events)} /> : <ActivityLog events={events} />}
    </div>
  );
}

function ActivityLog({ events }: { events: Ev[] }) {
  const [filter, setFilter] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const shown = useMemo(() => events.filter((e) => !filter || JSON.stringify(e).toLowerCase().includes(filter.toLowerCase())).slice(-1500), [events, filter]);
  const agents = useMemo(() => {
    const m = new Map<string, { status: string; tools: number; workers: number }>();
    for (const e of events) {
      if (e.kind === "run.started") m.clear();
      if (e.kind === "agent.start") m.set(e.actor, { status: "trabajando", tools: 0, workers: 0 });
      const a = m.get(e.actor);
      if (!a) continue;
      if (e.kind === "tool") a.tools++;
      if (e.kind === "worker") a.workers++;
      if (e.kind === "agent.done") a.status = "listo";
      if (e.kind === "agent.incomplete" || e.kind === "budget") a.status = "incompleto";
    }
    return [...m.entries()];
  }, [events]);
  const providers = useMemo(() => events.filter((e) => e.kind === "provider").slice(-6), [events]);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [shown.length]);

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6">
          <Card title="Agentes" subtitle="Especialistas creados por el orquestador">
            {!agents.length ? <Empty icon={<Bot className="h-8 w-8" />}>Aparecen al iniciar una revisión.</Empty> : (
              <ul className="space-y-2">
                {agents.map(([name, a]) => (
                  <li key={name} className="rounded-xl border border-slate-200/80 px-3 py-2.5">
                    <div className="flex items-center justify-between"><span className="text-sm font-medium">{name}</span>
                      <Badge tone={a.status === "listo" ? "green" : a.status === "incompleto" ? "red" : "indigo"} dot>{a.status}</Badge></div>
                    <div className="mt-1 text-[11px] text-slate-500">{a.tools} llamadas a herramientas · {a.workers} workers en sandbox</div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Card title="Modelo que respondió" subtitle="Cada cambio de proveedor queda registrado">
            {!providers.length ? <Empty>Sin llamadas al LLM todavía.</Empty> : (
              <ul className="space-y-2 text-sm">
                {providers.map((e, i) => (
                  <li key={i} className="flex items-center justify-between">
                    <span className="flex items-center gap-2">{e.data.provider === "gemini" ? <Cloud className="h-4 w-4 text-indigo-500" /> : <Cpu className="h-4 w-4 text-amber-600" />}<span className="font-mono text-xs">{e.data.model}</span></span>
                    <span className="text-[11px] text-slate-400">{e.ts.slice(11, 19)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
        <section className="card fade-up overflow-hidden lg:col-span-2">
          <div className="flex items-center justify-between border-b border-white/5 bg-slate-950 px-4 py-2.5">
            <div className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" /><span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" /><span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
              <span className="ml-2 font-mono text-[11px] text-slate-400">events.jsonl · {events.length}</span></div>
            <input className="w-44 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 font-mono text-[11px] text-slate-200 outline-none placeholder:text-slate-500 focus:border-indigo-400" placeholder="filtrar…" value={filter} onChange={(e) => setFilter(e.target.value)} />
          </div>
          <div className="scroll-thin h-[600px] overflow-auto bg-slate-950 p-4 font-mono text-[11.5px] leading-5 text-slate-300">
            {shown.map((e, i) => (
              <div key={i} className="whitespace-pre-wrap">
                <span className="text-slate-600">{e.ts.slice(11, 19)} </span>
                <span className={ACTOR_COLOR(e.actor)}>{e.actor}</span>{" "}
                <span className="text-slate-100">{e.kind}</span>{" "}
                <span className="text-slate-400">{e.data?.msg ?? e.data?.tool ?? e.data?.file ?? ""}</span>
              </div>
            ))}
            <div ref={end} />
          </div>
        </section>
      </div>
    </div>
  );
}

// ---------- dossier ----------

const DTABS = [
  { id: "evidence", label: "Evidencia", icon: Microscope },
  { id: "methods", label: "Metodología", icon: ClipboardList },
  { id: "data", label: "Datos y código", icon: Database },
  { id: "gaps", label: "Vacíos y preguntas", icon: FileSearch },
  { id: "prov", label: "Procedencia", icon: ShieldAlert },
];

export function DossierView({ p, dossiers, paper, setPaper }: { p: Project; dossiers: Dossier[]; paper?: string; setPaper: (s: string) => void }) {
  const [tab, setTab] = useState("evidence");
  const d = dossiers.find((x) => x.paper_id === paper) ?? dossiers[0];
  if (!d) return <Empty icon={<FileText className="h-8 w-8" />}>Todavía no hay dossiers. Inicia una revisión desde Resumen.</Empty>;
  const pid = d.paper_id;
  const rp = d.reproducibility;
  const pv = d.provenance;

  return (
    <div className="space-y-6">
      <div className="scroll-thin -mx-1 flex gap-2 overflow-x-auto px-1 pb-1">
        {dossiers.map((x) => (
          <button key={x.paper_id} onClick={() => setPaper(x.paper_id)}
            className={`shrink-0 rounded-full px-3.5 py-1.5 text-xs font-medium transition ${x.paper_id === pid ? "bg-slate-900 text-white shadow" : "border border-slate-200 bg-white text-slate-600 hover:border-slate-300"}`}>{x.paper_id}</button>
        ))}
      </div>

      <section className="card fade-up overflow-hidden">
        <div className="bg-slate-900 px-7 py-6 text-white">
          <div className="flex flex-wrap items-center gap-2 text-[11px]">
            <span className="font-mono text-slate-400">{pid}</span>
            {d.doi && <span className="font-mono text-slate-400">· DOI {d.doi}</span>}
            {d.field && d.field !== "unknown" && <span className="rounded-full bg-white/10 px-2 py-0.5 text-slate-200">{d.field}</span>}
            {d.study_type && d.study_type !== "unknown" && <span className="rounded-full bg-white/10 px-2 py-0.5 text-slate-200">{d.study_type}</span>}
          </div>
          <h1 className="mt-2 max-w-4xl text-2xl font-semibold leading-snug tracking-tight">{d.title}</h1>
          <p className="mt-3 max-w-4xl text-sm leading-6 text-slate-300">{d.summary}</p>
        </div>
        <div className="grid divide-y divide-slate-100 sm:grid-cols-4 sm:divide-x sm:divide-y-0">
          <Fact label="Recomendación"><Badge>{d.recommendation}</Badge><span className="ml-2 text-xs text-slate-500">confianza {d.confidence}</span></Fact>
          <Fact label={`Guía · ${d.appraisal?.guideline ?? "—"}`}>
            {typeof d.appraisal_score === "number" ? <div className="flex items-center gap-2"><span className="font-semibold tabular-nums">{d.appraisal_score}%</span><Meter value={d.appraisal_score} /></div> : <span className="text-xs text-slate-500">no evaluada</span>}
          </Fact>
          <Fact label="Reproducibilidad">{rp ? <Badge>{rp.status}</Badge> : "—"}{rp && <span className="ml-2 text-xs text-slate-500">{rp.sandbox_runs} ejecuciones</span>}</Fact>
          <Fact label="Modelo de lenguaje"><ProviderTag text={providerOf(d)} /><span className="ml-2 font-mono text-[11px] text-slate-500">{Object.keys(pv?.models ?? {}).map((m) => m.replace("ollama:", "")).join(", ")}</span></Fact>
        </div>
        {d.recommendation_rationale && <div className="border-t border-slate-100 px-7 py-4 text-sm leading-6 text-slate-600">{d.recommendation_rationale}</div>}
      </section>

      <div className="inline-flex flex-wrap gap-1 rounded-xl bg-slate-100/80 p-1">
        {DTABS.map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)} className={`tab inline-flex items-center gap-1.5 ${tab === t.id ? "tab-active" : ""}`}><t.icon className="h-3.5 w-3.5" /> {t.label}</button>
        ))}
      </div>

      {tab === "evidence" && (
        <div className="space-y-4">
          {d.claims.map((c) => (
            <article key={c.id} className="card fade-up p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex max-w-3xl gap-3">
                  <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-xs font-semibold text-slate-600">{c.id}</span>
                  <p className="text-[15px] font-medium leading-snug text-slate-800">{c.text}</p>
                </div>
                <div className="flex flex-col items-end gap-1.5">
                  <div className="flex items-center gap-2">
                    {c.agents_disagree && <span title="Los agentes no coincidieron"><AlertTriangle className="h-4 w-4 text-amber-500" /></span>}
                    <Badge dot>{c.verdict}</Badge>
                  </div>
                  {c.certainty && <Certainty level={c.certainty.level} />}
                </div>
              </div>
              {c.certainty && c.certainty.reasons.length > 0 && <p className="ml-9 mt-2 text-xs text-slate-500">{c.certainty.reasons.join(" · ")}</p>}
              {c.challenge && (
                <div className="ml-9 mt-3 flex gap-2 rounded-xl border border-violet-200 bg-violet-50 p-3 text-xs text-violet-800">
                  <Scale className="h-4 w-4 shrink-0" /><span><b>Escéptico</b> (antes: {c.challenge.before}): {c.challenge.issue}</span>
                </div>
              )}
              <div className="ml-9 mt-4 space-y-4">
                {c.assessments.map((a, i) => (
                  <div key={i} className="border-l-2 border-slate-200 pl-4">
                    <div className="flex flex-wrap items-center gap-2 text-xs"><span className="font-semibold text-slate-700">{a.agent}</span><Badge>{a.verdict}</Badge><span className="text-slate-400">confianza {a.confidence}</span></div>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{a.rationale}</p>
                    {a.reproduction && <p className="mt-1.5 rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-800"><b>Reproducción:</b> {a.reproduction}{a.worker_id && <span className="font-mono"> · worker {a.worker_id}</span>}</p>}
                    {a.evidence.map((e, j) => <Cite key={j} project={p.id} paper={pid} e={e} />)}
                  </div>
                ))}
                {!c.assessments.length && <p className="text-xs text-slate-400">Ningún agente evaluó este claim.</p>}
                {c.related_checks?.map((rc, i) => (
                  <div key={i} className={`flex gap-2 rounded-lg px-3 py-2 text-xs ${rc.status === "verified" ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800"}`}>
                    {rc.status === "verified" ? <CheckCircle2 className="h-3.5 w-3.5 shrink-0" /> : <XCircle className="h-3.5 w-3.5 shrink-0" />}<span>Chequeo estadístico automático: {rc.detail}</span>
                  </div>
                ))}
              </div>
            </article>
          ))}
        </div>
      )}

      {tab === "methods" && <Methods d={d} p={p} />}

      {tab === "data" && (
        <div className="grid gap-6 lg:grid-cols-3">
          {(["verified", "failed", "not_run"] as const).map((k) => {
            const items = d.data_code_checks.filter((x) => x.status === k);
            const title = { verified: "Verificado", failed: "Falló", not_run: "No ejecutado / no evaluable" }[k];
            return (
              <Card key={k} title={<span className="flex items-center gap-2">{title}<Badge>{k}</Badge></span>} subtitle={`${items.length} chequeos`}>
                {!items.length ? <Empty>Ninguno.</Empty> : (
                  <ul className="space-y-4">
                    {items.map((x, i) => (
                      <li key={i}>
                        <div className="text-sm font-medium text-slate-800">{x.item}</div>
                        <p className="mt-1 text-xs leading-relaxed text-slate-500">{x.detail}{x.worker_id && <span className="font-mono"> · worker {x.worker_id}</span>}</p>
                        {x.evidence?.map((e, j) => <Cite key={j} project={p.id} paper={pid} e={e} />)}
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            );
          })}
        </div>
      )}

      {tab === "gaps" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Problemas documentados" subtitle="Cosas que están mal, con su fuente">
            {!d.problems.filter((x) => x.type === "documented_problem").length ? <Empty>Ninguno encontrado.</Empty> : (
              <ul className="space-y-4">{d.problems.filter((x) => x.type === "documented_problem").map((x, i) => <li key={i} className="text-sm text-slate-700">{x.description}{x.evidence?.map((e, j) => <Cite key={j} project={p.id} paper={pid} e={e} />)}</li>)}</ul>
            )}
          </Card>
          <div className="space-y-6">
            <Card title="Información faltante" subtitle="Cosas que el paper no reporta">
              {!d.problems.filter((x) => x.type !== "documented_problem").length ? <Empty>Ninguna.</Empty> : (
                <ul className="space-y-2 text-sm text-slate-700">{d.problems.filter((x) => x.type !== "documented_problem").map((x, i) => <li key={i} className="flex gap-2"><span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-slate-400" />{x.description}</li>)}</ul>
              )}
            </Card>
            <Card title="Preguntas para los autores">
              {!d.questions.length ? <Empty>Ninguna.</Empty> : <ol className="space-y-2 text-sm text-slate-700">{d.questions.map((q, i) => <li key={i} className="flex gap-3"><span className="font-semibold tabular-nums text-slate-400">{i + 1}</span>{q}</li>)}</ol>}
            </Card>
          </div>
        </div>
      )}

      {tab === "prov" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Procedencia de la revisión" subtitle="Qué proveedor y qué modelos produjeron este dossier">
            {!pv ? <Empty>Dossier generado con una versión anterior: vuelve a revisar para ver la procedencia.</Empty> : (
              <div className="space-y-4 text-sm">
                <div className="flex items-center gap-2"><ProviderTag text={pv.provider} /><span className="text-slate-700">{pv.provider}</span></div>
                <table className="w-full text-xs">
                  <thead><tr className="text-left text-slate-400"><th className="pb-2 font-medium">Modelo</th><th className="pb-2 text-right font-medium">Llamadas</th><th className="pb-2 text-right font-medium">Tokens entrada</th><th className="pb-2 text-right font-medium">Tokens salida</th></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {Object.entries(pv.models).map(([m, v]) => (
                      <tr key={m}><td className="py-2 font-mono">{m}</td><td className="py-2 text-right tabular-nums">{v.calls}</td><td className="py-2 text-right tabular-nums">{v.tokens_in.toLocaleString()}</td><td className="py-2 text-right tabular-nums">{v.tokens_out.toLocaleString()}</td></tr>
                    ))}
                    {!Object.keys(pv.models).length && <tr><td colSpan={4} className="py-2 text-slate-400">Sin llamadas a modelos.</td></tr>}
                  </tbody>
                </table>
                <dl className="grid grid-cols-2 gap-3 text-xs">
                  {[["Costo (estimado)", `$${pv.usd}`], ["Tiempo", `${pv.seconds} s`], ["Caché", `${pv.cache_hits} aciertos`], ["Reintentos / respaldos", `${pv.retries} / ${pv.fallbacks}`],
                    ...(pv.estimate ? [["Costo estimado (pipeline)", `$${pv.estimate.usd}`], ["Tokens estimados", `${pv.estimate.tokens_in.toLocaleString()} / ${pv.estimate.tokens_out.toLocaleString()}`]] : []),
                    ["Citas revisadas", d.run.citations.checked], ["Citas rechazadas", d.run.citations.rejected], ["Fecha", pv.date], ["Software", pv.software]].map(([k, v]) => (
                    <div key={String(k)} className="rounded-lg bg-slate-50 px-3 py-2"><dt className="text-slate-500">{k}</dt><dd className="mt-0.5 font-medium text-slate-800">{v}</dd></div>
                  ))}
                </dl>
              </div>
            )}
          </Card>
          <Card title="Limitaciones de esta revisión" subtitle="Declaradas automáticamente">
            {pv?.estimate && <p className="mb-3 rounded-xl bg-slate-50 px-3 py-2 text-xs text-slate-600"><b>Costo estimado:</b> {pv.estimate.basis}</p>}
            {!pv?.limitations?.length ? <Empty>Sin limitaciones registradas.</Empty> : (
              <ul className="space-y-2">{pv.limitations.map((x, i) => <li key={i} className="flex gap-2 rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />{x}</li>)}</ul>
            )}
            <OpenBtn path={`runs/${pid}/dossier.md`} label="Ver dossier.md" />
            <OpenBtn path={`runs/${pid}/dossier.json`} label="Ver dossier.json" />
          </Card>
        </div>
      )}
    </div>
  );
}

function OpenBtn({ path, label }: { path: string; label: string }) {
  const open = useViewer();
  return <button className="btn-ghost mr-2 mt-5" onClick={() => open(path)}><FileText className="h-4 w-4" /> {label}</button>;
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return <div className="px-6 py-4"><div className="label">{label}</div><div className="mt-2 flex items-center">{children}</div></div>;
}

function Methods({ d, p }: { d: Dossier; p: Project }) {
  const a = d.appraisal;
  if (!a) return <Empty>Dossier generado con una versión anterior: vuelve a revisar para ver la evaluación metodológica.</Empty>;
  return (
    <div className="space-y-6">
      <Card title={`Lista de verificación ${a.guideline}`} subtitle={`Guía de reporte para ${a.scope}`} pad={false}
        action={typeof d.appraisal_score === "number" ? <span className="text-sm font-semibold tabular-nums">{d.appraisal_score}% completo</span> : undefined}>
        {a.offline && <div className="mx-5 mb-3 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800">Sin modelo de lenguaje: los ítems no se evaluaron.</div>}
        <table className="w-full text-sm">
          <thead><tr className="border-y border-slate-100 bg-slate-50/60 text-left text-[11px] uppercase tracking-wide text-slate-500"><th className="px-5 py-2 font-medium">Ítem</th><th className="px-3 py-2 font-medium">Estado</th><th className="px-5 py-2 font-medium">Nota y fuente</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {a.items.map((it, i) => (
              <tr key={i} className="align-top">
                <td className="w-1/3 px-5 py-3 font-medium text-slate-700">{it.item}</td>
                <td className="px-3 py-3"><Badge dot>{it.status}</Badge></td>
                <td className="px-5 py-3 text-xs text-slate-600">{it.note}{it.evidence?.map((e, j) => <Cite key={j} project={p.id} paper={d.paper_id} e={e} />)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Riesgo de sesgo" subtitle="Juicio por dominio, basado en el texto">
          {!a.risk_of_bias.length ? <Empty>No evaluado.</Empty> : (
            <ul className="space-y-3">
              {a.risk_of_bias.map((r, i) => (
                <li key={i} className="rounded-xl border border-slate-200/80 p-3">
                  <div className="flex items-center justify-between"><span className="text-sm font-medium capitalize">{r.domain.replace("_", " ")}</span><RobBadge j={r.judgement} /></div>
                  <p className="mt-1 text-xs leading-relaxed text-slate-600">{r.rationale}</p>
                  {r.evidence?.map((e, j) => <Cite key={j} project={p.id} paper={d.paper_id} e={e} />)}
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="Amenazas a la validez">
          {!a.threats_to_validity.length ? <Empty>Ninguna registrada.</Empty> : (
            <ul className="space-y-2 text-sm text-slate-700">{a.threats_to_validity.map((t, i) => <li key={i} className="flex gap-2"><ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />{t}</li>)}</ul>
          )}
        </Card>
      </div>
    </div>
  );
}

// ---------- collection ----------

export function Collection({ p, dossiers, refreshKey, go }: { p: Project; dossiers: Dossier[]; refreshKey: unknown; go: (v: string, paper?: string) => void }) {
  const [md, setMd] = useState<string | null>(null);
  useEffect(() => { api.text(p.id, "runs/collection_summary.md").then(setMd); }, [p.id, refreshKey]);
  if (!dossiers.length) return <Empty icon={<FileText className="h-8 w-8" />}>El resumen de la colección aparece al terminar una revisión.</Empty>;
  const sections = md ? md.split(/\n## /).slice(1).filter((s) => !/^Run\b/.test(s)) : [];
  return (
    <div className="space-y-6">
      <div><div className="label">Colección</div><h1 className="mt-1 text-3xl font-semibold tracking-tight">Síntesis entre papers</h1></div>
      <Card title="Matriz de veredictos" pad={false}>
        <table className="w-full text-sm">
          <thead><tr className="border-y border-slate-100 bg-slate-50/60 text-left text-[11px] uppercase tracking-wide text-slate-500">
            <th className="px-5 py-2 font-medium">Paper</th><th className="px-3 py-2 font-medium">Claims</th><th className="w-48 px-3 py-2 font-medium">Veredictos</th><th className="px-3 py-2 font-medium">Guía</th><th className="px-3 py-2 font-medium">Reproducibilidad</th><th className="px-3 py-2 font-medium">Modelo</th><th className="px-5 py-2 text-right font-medium">Recomendación</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {dossiers.map((d) => (
              <tr key={d.paper_id} className="cursor-pointer hover:bg-slate-50/70" onClick={() => go("dossier", d.paper_id)}>
                <td className="px-5 py-3 font-medium text-slate-800">{d.paper_id}</td>
                <td className="px-3 py-3 tabular-nums">{d.claims.length}</td>
                <td className="px-3 py-3"><Stack parts={verdictParts(d.claims)} /></td>
                <td className="px-3 py-3 text-xs">{d.appraisal?.guideline ?? "—"}{typeof d.appraisal_score === "number" ? ` · ${d.appraisal_score}%` : ""}</td>
                <td className="px-3 py-3">{d.reproducibility ? <Badge>{d.reproducibility.status}</Badge> : "—"}</td>
                <td className="px-3 py-3"><ProviderTag text={providerOf(d)} /></td>
                <td className="px-5 py-3 text-right"><Badge>{d.recommendation}</Badge></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      <div className="grid gap-6 lg:grid-cols-2">
        {sections.map((s, i) => {
          const [head, ...body] = s.split("\n");
          const lines = body.filter((l) => l.trim() && !l.startsWith("<sub>"));
          return (
            <Card key={i} title={head}>
              <ul className="space-y-2 text-sm text-slate-700">
                {lines.map((l, j) => l.startsWith("- ") ? <li key={j} className="flex gap-2"><span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-slate-400" />{l.slice(2)}</li> : <p key={j} className="leading-relaxed">{l}</p>)}
              </ul>
            </Card>
          );
        })}
      </div>
    </div>
  );
}

// ---------- search ----------

export function Search({ p }: { p: Project }) {
  const papers = (p.papers ?? []).filter((x) => x.ingested).map((x) => x.paper_id);
  const [paper, setPaper] = useState(papers[0] ?? "");
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<any[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (!papers.length) return <Empty icon={<SearchIcon className="h-8 w-8" />}>Ingiere al menos un paper para buscar en su índice.</Empty>;
  async function go() {
    setErr(null); setBusy(true);
    try { setHits(await api.search(p.id, paper || papers[0], q)); } catch (e) { setErr(String(e)); } finally { setBusy(false); }
  }
  return (
    <div className="space-y-6">
      <div><div className="label">Buscar</div><h1 className="mt-1 text-3xl font-semibold tracking-tight">Índice híbrido del paper</h1><p className="mt-1 text-sm text-slate-500">Búsqueda semántica + léxica sobre páginas, tablas y código, con su ubicación exacta.</p></div>
      <div className="card flex flex-wrap gap-2 p-3">
        <select className="input w-auto" value={paper} onChange={(e) => setPaper(e.target.value)}>{papers.map((x) => <option key={x}>{x}</option>)}</select>
        <div className="relative min-w-[240px] flex-1">
          <SearchIcon className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input className="input pl-9" placeholder="p.ej. allele frequency of APOE e4 in familial AD" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && q && go()} />
        </div>
        <button className="btn-primary" disabled={!q || busy} onClick={go}>{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <SearchIcon className="h-4 w-4" />} Buscar</button>
      </div>
      {err && <div className="card p-4 text-sm text-rose-600">{err}</div>}
      <div className="space-y-3">
        {hits?.map((h, i) => (
          <div key={i} className="card fade-up p-4">
            <div className="flex items-center justify-between gap-3 text-xs"><span className="font-mono text-indigo-600">{h.cite}</span>
              <span className="flex items-center gap-2 text-slate-400"><Badge>{h.kind}</Badge><span className="tabular-nums">{Number(h.score).toFixed(3)}</span></span></div>
            <p className="mt-2 line-clamp-5 whitespace-pre-wrap text-sm leading-relaxed text-slate-600">{h.text}</p>
          </div>
        ))}
        {hits && !hits.length && <Empty>Sin resultados.</Empty>}
      </div>
    </div>
  );
}
