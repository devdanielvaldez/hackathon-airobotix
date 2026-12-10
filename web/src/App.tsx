import { useCallback, useEffect, useRef, useState } from "react";
import { Activity as ActivityIcon, BookOpenCheck, Cloud, ChevronRight, Cpu, FileText, FolderOpen, LayoutDashboard, Library, Plus, RefreshCw, Search as SearchIcon, WifiOff } from "lucide-react";
import { api, Ev, LlmStatus, Project } from "./api";
import { ViewerProvider } from "./viewer";
import { Files, Overview } from "./screens";
import { Activity, Collection, DossierView, Search, lastProvider, runState, useDossiers, useEvents } from "./views";

const NAV = [
  { id: "overview", label: "Resumen", icon: LayoutDashboard },
  { id: "files", label: "Archivos", icon: FolderOpen },
  { id: "activity", label: "Actividad", icon: ActivityIcon },
  { id: "dossier", label: "Dossiers", icon: FileText },
  { id: "collection", label: "Colección", icon: Library },
  { id: "search", label: "Buscar", icon: SearchIcon },
];

export default function App() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [current, setCurrent] = useState<string | null>(() => { try { return localStorage.getItem("vp.project"); } catch { return null; } });
  const [view, setView] = useState("overview");
  const [creating, setCreating] = useState(false);
  const [online, setOnline] = useState<boolean | null>(null);

  const loadProjects = useCallback(() => api.projects().then((p) => { setProjects(p); setOnline(true); }).catch(() => setOnline(false)), []);
  useEffect(() => { loadProjects(); }, [loadProjects]);
  useEffect(() => { try { if (current) localStorage.setItem("vp.project", current); } catch { /* private mode */ } }, [current]);

  const valid = projects.find((p) => p.id === current) ? current : projects[0]?.id ?? null;

  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col bg-slate-950 text-slate-300">
        <div className="flex items-center gap-3 px-5 py-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/15 bg-white/5 text-[13px] font-semibold tracking-tight text-white">VP</div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-white">VeriPaper</div>
            <div className="text-[11px] text-slate-400">revisión científica reproducible</div>
          </div>
        </div>

        <div className="px-3">
          <div className="flex items-center justify-between px-2 pb-2 text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-400">
            Proyectos
            <button title="Nuevo proyecto" className="rounded-md p-1 text-slate-400 hover:bg-white/10 hover:text-white" onClick={() => setCreating(true)}><Plus className="h-3.5 w-3.5" /></button>
          </div>
          <ul className="scroll-thin max-h-52 space-y-0.5 overflow-auto">
            {projects.map((p) => (
              <li key={p.id}>
                <button onClick={() => { setCurrent(p.id); setView("overview"); setCreating(false); }}
                  className={`flex w-full items-center gap-2 truncate rounded-lg px-3 py-1.5 text-left text-sm transition ${p.id === valid && !creating ? "bg-white/10 text-white" : "text-slate-300 hover:bg-white/5 hover:text-white"}`}>
                  <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${p.id === valid ? "bg-indigo-400" : "bg-slate-600"}`} />
                  <span className="truncate">{p.name}</span>
                </button>
              </li>
            ))}
            {!projects.length && <li className="px-3 py-1.5 text-xs text-slate-500">Ninguno todavía</li>}
          </ul>
        </div>

        {valid && !creating && (
          <nav className="mt-6 space-y-0.5 px-3">
            <div className="px-2 pb-2 text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-400">Módulos</div>
            {NAV.map((n) => (
              <button key={n.id} onClick={() => setView(n.id)}
                className={`group flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${view === n.id ? "bg-white/10 text-white" : "text-slate-300 hover:bg-white/5 hover:text-white"}`}>
                <n.icon className={`h-4 w-4 ${view === n.id ? "text-indigo-300" : "text-slate-500 group-hover:text-slate-300"}`} /> {n.label}
              </button>
            ))}
          </nav>
        )}

        <div className="mt-auto space-y-1 border-t border-white/5 px-5 py-4 text-[11px] text-slate-500">
          <div className="flex items-center gap-1.5">
            <span className={`h-1.5 w-1.5 rounded-full ${online ? "bg-emerald-400" : online === false ? "bg-rose-400" : "bg-slate-500"}`} />
            API {online === null ? "…" : online ? "conectada" : "sin conexión"}
          </div>
          <div>© 2026 Daniel Valdez</div>
        </div>
      </aside>

      <main className="min-w-0 flex-1">
        {creating ? (
          <NewProject onCancel={() => setCreating(false)} onCreated={(p) => { setCreating(false); loadProjects(); setCurrent(p.id); setView("files"); }} />
        ) : valid ? (
          <ProjectPage key={valid} id={valid} view={view} setView={setView} />
        ) : (
          <Welcome onNew={() => setCreating(true)} online={online} />
        )}
      </main>
    </div>
  );
}

/** Which LLM is (or would be) answering: live events win over the probe. */
function ProviderPill({ events }: { events: Ev[] }) {
  const [st, setSt] = useState<LlmStatus | null>(null);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const load = useCallback(() => { setLoading(true); api.llm().then(setSt).catch(() => setSt(null)).finally(() => setLoading(false)); }, []);
  useEffect(() => { load(); const t = setInterval(load, 120000); return () => clearInterval(t); }, [load]);
  useEffect(() => {
    const f = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", f);
    return () => document.removeEventListener("mousedown", f);
  }, []);
  const live = lastProvider(events);
  const running = runState(events);
  const active = running && live ? live.provider : st?.active ?? "offline";
  const model = running && live ? live.model : active === "gemini" ? st?.gemini.reasoning : active === "ollama" ? st?.ollama.reasoning : null;
  const style = active === "gemini" ? "border-indigo-200 bg-indigo-50 text-indigo-700" : active === "ollama" ? "border-amber-200 bg-amber-50 text-amber-800" : "border-slate-200 bg-slate-100 text-slate-600";
  const Icon = active === "gemini" ? Cloud : active === "ollama" ? Cpu : WifiOff;

  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen((o) => !o)} className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition hover:shadow-sm ${style}`}>
        {running && <span className="relative flex h-2 w-2"><span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-current opacity-50" /><span className="relative inline-flex h-2 w-2 rounded-full bg-current" /></span>}
        <Icon className="h-3.5 w-3.5" />
        {active === "gemini" ? "Google Gemini" : active === "ollama" ? "Ollama local" : "Sin LLM (offline)"}
        {model && <span className="font-mono opacity-70">· {model}</span>}
      </button>
      {open && (
        <div className="fade-up absolute right-0 z-20 mt-2 w-[360px] rounded-2xl border border-slate-200 bg-white p-4 text-sm shadow-xl shadow-slate-900/10">
          <div className="flex items-center justify-between">
            <div className="font-semibold text-slate-800">Proveedor de lenguaje</div>
            <button className="btn-ghost px-2 py-1 text-xs" onClick={load}><RefreshCw className={`h-3 w-3 ${loading ? "animate-spin" : ""}`} /> Probar</button>
          </div>
          <p className="mt-1 text-xs text-slate-500">Gemini es el principal. Si falla (sin créditos, cuota o key inválida) cada llamada pasa sola a Ollama local.</p>
          {st ? (
            <div className="mt-3 space-y-3">
              <div className="rounded-xl border border-slate-200 p-3">
                <div className="flex items-center justify-between"><span className="flex items-center gap-2 font-medium"><Cloud className="h-4 w-4 text-indigo-500" /> Google Gemini</span>
                  <span className={`text-xs font-medium ${st.gemini.ok ? "text-emerald-600" : "text-rose-600"}`}>{!st.gemini.configured ? "sin configurar" : st.gemini.ok ? "disponible" : "no disponible"}</span></div>
                <div className="mt-1 font-mono text-[11px] text-slate-500">{st.gemini.reasoning} · {st.gemini.fast}</div>
                {st.gemini.error && <div className="mt-1 text-[11px] text-rose-600">{st.gemini.error}</div>}
              </div>
              <div className="rounded-xl border border-slate-200 p-3">
                <div className="flex items-center justify-between"><span className="flex items-center gap-2 font-medium"><Cpu className="h-4 w-4 text-amber-600" /> Ollama (local)</span>
                  <span className={`text-xs font-medium ${st.ollama.ok ? "text-emerald-600" : "text-rose-600"}`}>{st.ollama.ok ? "disponible" : "no responde"}</span></div>
                <div className="mt-1 font-mono text-[11px] text-slate-500">{st.ollama.reasoning ?? "—"} · {st.ollama.fast ?? "—"}</div>
                {!st.ollama.ok && <div className="mt-1 text-[11px] text-slate-500">Arranca la app de Ollama o <code>ollama serve</code>.</div>}
              </div>
              {running && live && <div className="text-xs text-slate-500">Ahora mismo responde: <b>{live.provider === "gemini" ? "Gemini" : "Ollama"}</b> <span className="font-mono">{live.model}</span></div>}
            </div>
          ) : <div className="mt-3 text-xs text-slate-500">Consultando…</div>}
        </div>
      )}
    </div>
  );
}

function ProjectPage({ id, view, setView }: { id: string; view: string; setView: (v: string) => void }) {
  const [p, setP] = useState<Project | null>(null);
  const [paper, setPaper] = useState<string | undefined>();
  const events = useEvents(id);
  const running = runState(events);
  const load = useCallback(() => api.project(id).then(setP), [id]);
  const doneCount = events.filter((e) => e.kind === "dossier" || e.kind === "project.done").length;
  useEffect(() => { load(); }, [doneCount, load]);
  const dossiers = useDossiers(p, doneCount);

  const title = NAV.find((n) => n.id === view)?.label;
  const go = (v: string, pp?: string) => { setView(v); if (pp) setPaper(pp); };

  return (
    <>
      <header className="sticky top-0 z-10 border-b border-slate-200/70 bg-white/70 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-8 py-3">
          <div className="flex min-w-0 items-center gap-1.5 text-sm text-slate-500">
            <span>Proyectos</span><ChevronRight className="h-3.5 w-3.5" />
            <span className="truncate font-medium text-slate-800">{p?.name ?? "…"}</span><ChevronRight className="h-3.5 w-3.5" />
            <span>{title}</span>
          </div>
          <div className="flex items-center gap-3">
            {running && <span className="hidden items-center gap-2 text-xs font-medium text-indigo-600 sm:flex"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-indigo-500" /> revisión en curso</span>}
            <ProviderPill events={events} />
          </div>
        </div>
      </header>
      {!p ? <div className="p-8 text-sm text-slate-400">Cargando…</div> : (
        <ViewerProvider project={id}>
        <div className="mx-auto max-w-7xl px-8 py-8">
          {view === "overview" && <Overview p={p} events={events} dossiers={dossiers} onChanged={load} go={go} />}
          {view === "files" && <Files p={p} onChanged={load} />}
          {view === "activity" && <Activity events={events} />}
          {view === "dossier" && <DossierView p={p} dossiers={dossiers} paper={paper} setPaper={setPaper} />}
          {view === "collection" && <Collection p={p} dossiers={dossiers} refreshKey={doneCount} go={go} />}
          {view === "search" && <Search p={p} />}
        </div>
        </ViewerProvider>
      )}
    </>
  );
}

function NewProject({ onCancel, onCreated }: { onCancel: () => void; onCreated: (p: Project) => void }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [instructions, setInstructions] = useState("");
  const [err, setErr] = useState<string | null>(null);
  return (
    <div className="mx-auto max-w-2xl px-8 py-14">
      <div className="label">Nuevo</div>
      <h1 className="mt-1 text-3xl font-semibold tracking-tight">Crear proyecto</h1>
      <p className="mt-2 text-sm text-slate-500">Un proyecto agrupa los papers de un caso, su contexto científico y los resultados de la revisión.</p>
      <div className="card mt-8 space-y-5 p-6">
        <label className="block space-y-1.5"><span className="label">Nombre</span><input className="input" autoFocus value={name} onChange={(e) => setName(e.target.value)} placeholder="Hackatón AI Robotix" /></label>
        <label className="block space-y-1.5"><span className="label">Descripción / tema</span><textarea className="input h-20" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Campo, pregunta de investigación, contexto…" /></label>
        <label className="block space-y-1.5"><span className="label">Instrucciones (qué quieres que haga)</span><textarea className="input h-20" value={instructions} onChange={(e) => setInstructions(e.target.value)} placeholder="p.ej. céntrate en la reproducibilidad estadística" /></label>
        {err && <p className="text-sm text-rose-600">{err}</p>}
        <div className="flex gap-2">
          <button className="btn-primary" disabled={!name.trim()} onClick={() => api.create({ name, description, instructions }).then(onCreated).catch((e) => setErr(String(e)))}>Crear proyecto</button>
          <button className="btn-ghost" onClick={onCancel}>Cancelar</button>
        </div>
      </div>
    </div>
  );
}

function Welcome({ onNew, online }: { onNew: () => void; online: boolean | null }) {
  return (
    <div className="mx-auto max-w-2xl px-8 py-24 text-center">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-xl bg-slate-900 text-white"><BookOpenCheck className="h-7 w-7" /></div>
      <h1 className="mt-6 text-3xl font-semibold tracking-tight">Revisión científica con agentes que reproducen el análisis</h1>
      <p className="mt-3 text-slate-500">Cada hallazgo cita su fuente exacta, un verificador descarta las citas inventadas y el dossier declara qué modelo hizo cada paso.</p>
      {online === false ? (
        <p className="mt-8 rounded-xl bg-rose-50 p-4 text-sm text-rose-700">No hay conexión con la API. Arranca <code className="font-mono">./run.sh ui</code> en la raíz del repo.</p>
      ) : (
        <button className="btn-primary mt-8" onClick={onNew}><Plus className="h-4 w-4" /> Crear proyecto</button>
      )}
    </div>
  );
}
