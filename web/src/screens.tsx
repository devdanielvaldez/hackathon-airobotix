import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowUpRight, CheckCircle2, ChevronDown, Cpu, Cloud, FileCode2, FileSpreadsheet, FileText, FileType2, FolderInput, Gauge, ImageIcon, Loader2, Microscope, Play, Settings2, ShieldAlert, Upload } from "lucide-react";
import { api, Dossier, Ev, Project } from "./api";
import { Badge, Certainty, Empty } from "./ui";
import { useViewer } from "./viewer";
import { runState } from "./views";

const VC = { Verified: "#10b981", Contradicted: "#f43f5e", "Cannot be assessed": "#94a3b8" } as const;
const count = (d: Dossier, v: string) => d.claims.filter((c) => c.verdict === v).length;
const CERT = ["insufficient", "very low", "low", "moderate", "high"];

// ======================================================================
// Overview
// ======================================================================

export function Overview({ p, events, dossiers, onChanged, go }: { p: Project; events: Ev[]; dossiers: Dossier[]; onChanged: () => void; go: (v: string, paper?: string) => void }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const running = runState(events);
  const papers = p.papers ?? [];
  const claims = dossiers.flatMap((d) => d.claims);
  const n = (v: string) => claims.filter((c) => c.verdict === v).length;
  const cites = dossiers.reduce((a, d) => a + (d.run?.citations?.checked ?? 0), 0);
  const rejected = dossiers.reduce((a, d) => a + (d.run?.citations?.rejected ?? 0), 0);
  const usd = dossiers.reduce((a, d) => a + (d.provenance?.usd ?? d.run?.budget?.usd ?? 0), 0);
  const est = dossiers.reduce((a, d) => a + (d.provenance?.estimate?.usd ?? 0), 0);
  const estMin = dossiers.reduce((a, d) => a + (d.provenance?.estimate?.minutes ?? 0), 0);
  const secs = dossiers.reduce((a, d) => a + (d.run?.seconds ?? 0), 0);
  const showEst = est > 0 && usd === 0;
  const recs = dossiers.reduce<Record<string, number>>((a, d) => ({ ...a, [d.recommendation]: (a[d.recommendation] ?? 0) + 1 }), {});
  const findings = dossiers.flatMap((d) => d.problems.filter((x) => x.type === "documented_problem" && x.agent !== "statcheck").slice(0, 1).map((x) => ({ d, text: x.description })));

  async function act(kind: "ingest" | "run") {
    setBusy(kind); setMsg(null);
    try {
      if (kind === "ingest") {
        const r = await api.ingest(p.id);
        setMsg(`Ingesta lista · ${r.reduce((a, x) => a + (x.chunks ?? 0), 0).toLocaleString()} fragmentos indexados en ${r.length} papers`);
      } else {
        await api.run(p.id);
        setMsg("Revisión iniciada. Síguela en Actividad.");
      }
      onChanged();
    } catch (e) { setMsg(String(e)); } finally { setBusy(null); }
  }

  return (
    <div className="space-y-8">
      {/* hero */}
      <section className="fade-up relative overflow-hidden rounded-3xl bg-slate-950 text-white shadow-xl shadow-slate-900/10">
        <div className="pointer-events-none absolute inset-0 opacity-[0.07]" style={{ backgroundImage: "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)", backgroundSize: "32px 32px" }} />
        <div className="relative px-8 pb-6 pt-8">
          <div className="flex flex-wrap items-start justify-between gap-6">
            <div className="max-w-2xl">
              <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">
                Proyecto {running && <span className="flex items-center gap-1.5 rounded-full bg-emerald-400/15 px-2 py-0.5 text-emerald-300"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />en curso</span>}
              </div>
              <h1 className="mt-2 text-4xl font-semibold tracking-tight">{p.name}</h1>
              {p.description && <p className="mt-2 text-[15px] text-slate-300">{p.description}</p>}
            </div>
            <div className="flex gap-2">
              <button className="btn border border-white/15 bg-white/5 text-white hover:bg-white/10" disabled={!!busy || !papers.length} onClick={() => act("ingest")}>
                {busy === "ingest" ? <Loader2 className="h-4 w-4 animate-spin" /> : <FolderInput className="h-4 w-4" />} Ingerir
              </button>
              <button className="btn bg-white text-slate-900 hover:bg-slate-100" disabled={!!busy || running || !papers.length} onClick={() => act("run")}>
                {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />} {running ? "Revisando…" : "Iniciar revisión"}
              </button>
            </div>
          </div>

          <dl className="mt-8 grid grid-cols-2 gap-px overflow-hidden rounded-2xl bg-white/10 lg:grid-cols-4">
            <HeroStat icon={<FileText className="h-4 w-4" />} label="Papers" value={papers.length} sub={`${dossiers.length} con dossier`} />
            <HeroStat icon={<Microscope className="h-4 w-4" />} label="Claims evaluados" value={claims.length} sub={`${n("Verified")} verified · ${n("Contradicted")} contradicted`} />
            <HeroStat icon={<CheckCircle2 className="h-4 w-4" />} label="Citas verificadas" value={cites} sub={`${rejected} rechazadas por el verificador`} accent="text-emerald-300" />
            <HeroStat icon={<Gauge className="h-4 w-4" />} label="Costo · tiempo"
              value={showEst ? <>${est.toFixed(3)}<span className="ml-1.5 text-lg font-medium text-slate-400">· ~{Math.round(estMin)} min</span></> : <>${usd.toFixed(3)}<span className="ml-1.5 text-lg font-medium text-slate-400">· {Math.round(secs)} s</span></>}
              sub={showEst ? "estimado con Gemini (proyección)" : "medido en esta ejecución"} />
          </dl>

          {claims.length > 0 && (
            <div className="mt-6">
              <div className="flex h-3 overflow-hidden rounded-full bg-white/10">
                {(Object.keys(VC) as (keyof typeof VC)[]).map((k) => n(k) > 0 && <div key={k} className="transition-all" style={{ width: `${(100 * n(k)) / claims.length}%`, background: VC[k] }} title={`${k}: ${n(k)}`} />)}
              </div>
              <div className="mt-2.5 flex flex-wrap gap-x-6 gap-y-1 text-xs text-slate-300">
                {(Object.keys(VC) as (keyof typeof VC)[]).map((k) => (
                  <span key={k} className="flex items-center gap-2"><span className="h-2 w-2 rounded-full" style={{ background: VC[k] }} />{k}<b className="tabular-nums text-white">{n(k)}</b><span className="text-slate-500">{claims.length ? Math.round((100 * n(k)) / claims.length) : 0}%</span></span>
                ))}
                <span className="ml-auto flex flex-wrap gap-2">{Object.entries(recs).map(([r, c]) => <span key={r} className="rounded-full border border-white/10 px-2 py-0.5 text-[11px]">{r} ×{c}</span>)}</span>
              </div>
            </div>
          )}
        </div>
      </section>

      {msg && <div className="card fade-up px-5 py-3 text-sm text-slate-600">{msg}</div>}

      <div className="grid gap-6 xl:grid-cols-3">
        {/* paper cards */}
        <section className="xl:col-span-2">
          <SectionHead title="Papers" sub="Haz clic en un paper para abrir su dossier" />
          {!papers.length ? (
            <Empty icon={<FolderInput className="h-8 w-8" />}>Sin papers todavía. <button className="text-indigo-600 underline" onClick={() => go("files")}>Importa o sube archivos</button>.</Empty>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {papers.map((x, i) => {
                const d = dossiers.find((d) => d.paper_id === x.paper_id);
                return <PaperCard key={x.paper_id} idx={i + 1} pid={x.paper_id} ingested={x.ingested} d={d} onOpen={() => d && go("dossier", x.paper_id)} />;
              })}
            </div>
          )}
        </section>

        {/* findings */}
        <section>
          <SectionHead title="Hallazgos clave" sub="Un problema documentado por paper" />
          <div className="space-y-3">
            {!findings.length && <Empty>Aparecen cuando hay dossiers.</Empty>}
            {findings.map(({ d, text }, i) => (
              <button key={i} onClick={() => go("dossier", d.paper_id)} className="card fade-up group block w-full p-4 text-left transition hover:-translate-y-0.5 hover:shadow-lg">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono text-[11px] text-slate-400">{d.paper_id}</span>
                  <ShieldAlert className="h-4 w-4 shrink-0 text-rose-400" />
                </div>
                <p className="mt-1.5 line-clamp-4 text-[13px] leading-relaxed text-slate-700">{text}</p>
                <span className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-indigo-600 opacity-0 transition group-hover:opacity-100">ver evidencia <ArrowUpRight className="h-3.5 w-3.5" /></span>
              </button>
            ))}
          </div>
        </section>
      </div>

      <ProjectSettings p={p} onChanged={onChanged} />
    </div>
  );
}

function HeroStat({ icon, label, value, sub, accent = "text-white" }: { icon: React.ReactNode; label: string; value: React.ReactNode; sub: string; accent?: string }) {
  return (
    <div className="bg-slate-950/80 px-5 py-4">
      <dt className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.1em] text-slate-400">{icon}{label}</dt>
      <dd className={`mt-2 text-3xl font-semibold tracking-tight tabular-nums ${accent}`}>{value}</dd>
      <dd className="mt-1 text-xs text-slate-400">{sub}</dd>
    </div>
  );
}

function SectionHead({ title, sub, right }: { title: string; sub?: string; right?: React.ReactNode }) {
  return (
    <div className="mb-3 flex items-end justify-between gap-3">
      <div><h2 className="text-base font-semibold text-slate-900">{title}</h2>{sub && <p className="text-xs text-slate-500">{sub}</p>}</div>
      {right}
    </div>
  );
}

function PaperCard({ idx, pid, ingested, d, onOpen }: { idx: number; pid: string; ingested: boolean; d?: Dossier; onOpen: () => void }) {
  const total = d?.claims.length ?? 0;
  const best = d ? d.claims.reduce((m, c) => Math.max(m, CERT.indexOf(c.certainty?.level ?? "insufficient")), 0) : 0;
  const local = d && /ollama/i.test(d.provenance?.provider ?? "");
  const manual = d && /manual/i.test(d.provenance?.provider ?? "");
  return (
    <button onClick={onOpen} disabled={!d} className="card fade-up group flex flex-col p-5 text-left transition enabled:hover:-translate-y-0.5 enabled:hover:shadow-lg disabled:opacity-70">
      <div className="flex items-start justify-between gap-3">
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-xs font-semibold text-white">{String(idx).padStart(2, "0")}</span>
        {d ? <Badge>{d.recommendation}</Badge> : <Badge tone="slate">{ingested ? "ingerido" : "pendiente"}</Badge>}
      </div>
      <h3 className="mt-3 line-clamp-2 text-[15px] font-semibold leading-snug text-slate-900">{d?.title && d.title !== pid ? d.title : pid}</h3>
      <div className="mt-1 truncate font-mono text-[11px] text-slate-400">{pid}</div>
      {d ? (
        <>
          <div className="mt-4 flex h-2 overflow-hidden rounded-full bg-slate-100">
            {(Object.keys(VC) as (keyof typeof VC)[]).map((k) => count(d, k) > 0 && <div key={k} style={{ width: `${(100 * count(d, k)) / total}%`, background: VC[k] }} />)}
          </div>
          <div className="mt-2 flex gap-4 text-xs text-slate-500">
            <span><b className="text-emerald-600">{count(d, "Verified")}</b> verified</span>
            <span><b className="text-rose-600">{count(d, "Contradicted")}</b> contradicted</span>
            <span><b className="text-slate-600">{count(d, "Cannot be assessed")}</b> n/e</span>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
            {d.appraisal?.guideline && <Badge tone="sky">{d.appraisal.guideline}</Badge>}
            {d.reproducibility && <Badge>{d.reproducibility.status}</Badge>}
            <span className="ml-auto flex items-center gap-1 text-[11px] text-slate-400">
              {manual ? "revisión manual" : local ? <><Cpu className="h-3 w-3" /> Ollama</> : <><Cloud className="h-3 w-3" /> Gemini</>}
            </span>
          </div>
          <div className="mt-2"><Certainty level={CERT[best]} /></div>
        </>
      ) : <p className="mt-4 text-xs text-slate-400">Sin dossier todavía.</p>}
    </button>
  );
}

function ProjectSettings({ p, onChanged }: { p: Project; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const [desc, setDesc] = useState(p.description);
  const [ins, setIns] = useState(p.instructions);
  const [saved, setSaved] = useState(false);
  useEffect(() => { setDesc(p.description); setIns(p.instructions); }, [p.id]);
  return (
    <section className="card">
      <button onClick={() => setOpen((o) => !o)} className="flex w-full items-center justify-between px-5 py-4 text-left">
        <span className="flex items-center gap-2 text-sm font-semibold text-slate-800"><Settings2 className="h-4 w-4 text-slate-400" /> Contexto científico del proyecto</span>
        <ChevronDown className={`h-4 w-4 text-slate-400 transition ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div className="border-t border-slate-100 p-5">
          <div className="grid gap-4 md:grid-cols-2">
            <label className="space-y-1.5"><span className="label">Descripción / tema</span><textarea className="input h-24" value={desc} onChange={(e) => setDesc(e.target.value)} /></label>
            <label className="space-y-1.5"><span className="label">Instrucciones y preguntas</span><textarea className="input h-24" value={ins} onChange={(e) => setIns(e.target.value)} /></label>
          </div>
          <button className="btn-ghost mt-4" onClick={async () => { await api.update(p.id, { description: desc, instructions: ins }); setSaved(true); onChanged(); setTimeout(() => setSaved(false), 1500); }}>
            {saved ? "Guardado ✓" : "Guardar"}
          </button>
        </div>
      )}
    </section>
  );
}

// ======================================================================
// Files
// ======================================================================

type F = { path: string; bytes: number };
const KIND = (p: string) => {
  const base = p.split("/").pop() ?? "";
  const e = base.includes(".") ? base.split(".").pop()!.toLowerCase() : "";
  if (e === "pdf") return { icon: FileType2, color: "text-rose-500 bg-rose-50", label: "PDF" };
  if (["csv", "tsv", "xlsx", "xls"].includes(e)) return { icon: FileSpreadsheet, color: "text-emerald-600 bg-emerald-50", label: e.toUpperCase() };
  if (["json", "jsonl"].includes(e)) return { icon: FileCode2, color: "text-amber-600 bg-amber-50", label: e.toUpperCase() };
  if (["py", "r", "rda", "rds", "sh"].includes(e)) return { icon: FileCode2, color: "text-violet-600 bg-violet-50", label: e.toUpperCase() };
  if (["png", "jpg", "jpeg", "svg", "gif"].includes(e)) return { icon: ImageIcon, color: "text-sky-600 bg-sky-50", label: e.toUpperCase() };
  return { icon: FileText, color: "text-slate-500 bg-slate-100", label: (e || "file").toUpperCase() };
};
const size = (b: number) => (b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);

export function Files({ p, onChanged }: { p: Project; onChanged: () => void }) {
  const [files, setFiles] = useState<F[]>([]);
  const [tab, setTab] = useState<"src" | "out">("src");
  const [q, setQ] = useState("");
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
  const outputs = files.filter((f) => f.path.startsWith("runs/") && /\.(md|json|jsonl)$/.test(f.path));
  const list = (tab === "src" ? sources : outputs).filter((f) => !q || f.path.toLowerCase().includes(q.toLowerCase()));
  const groups = useMemo(() => {
    const m = new Map<string, F[]>();
    for (const f of list) {
      const parts = f.path.split("/");
      const key = parts.length > 2 ? parts[1] : "colección";
      m.set(key, [...(m.get(key) ?? []), f]);
    }
    return [...m.entries()];
  }, [list]);
  const totalBytes = sources.reduce((a, f) => a + f.bytes, 0);
  const types = sources.reduce<Record<string, number>>((a, f) => { const k = KIND(f.path).label; return { ...a, [k]: (a[k] ?? 0) + 1 }; }, {});

  return (
    <div className="space-y-8">
      <section className="fade-up relative overflow-hidden rounded-3xl bg-slate-950 px-8 py-7 text-white">
        <div className="pointer-events-none absolute inset-0 opacity-[0.07]" style={{ backgroundImage: "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)", backgroundSize: "32px 32px" }} />
        <div className="relative flex flex-wrap items-end justify-between gap-6">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">Archivos</div>
            <h1 className="mt-2 text-4xl font-semibold tracking-tight">Material del estudio</h1>
            <p className="mt-2 text-[15px] text-slate-300">Papers, datos, suplementos y todo lo que produce la revisión.</p>
          </div>
          <div className="flex gap-8">
            <Mini label="Fuentes" value={sources.length} /><Mini label="Salidas" value={outputs.length} /><Mini label="Tamaño" value={size(totalBytes)} />
          </div>
        </div>
        <div className="relative mt-5 flex flex-wrap gap-2">
          {Object.entries(types).map(([k, v]) => <span key={k} className="rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-[11px] text-slate-300">{k} <b className="text-white">{v}</b></span>)}
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card p-5">
          <h3 className="text-sm font-semibold text-slate-800">Importar carpeta local</h3>
          <p className="mt-0.5 text-xs text-slate-500">Una subcarpeta por paper (paper.pdf, data/, README.md…) o una sola carpeta de paper.</p>
          <div className="mt-4 flex gap-2">
            <input className="input font-mono text-xs" placeholder="/Users/…/AI_Robotix_Hackathon_Papers" value={path} onChange={(e) => setPath(e.target.value)} />
            <button className="btn-primary shrink-0" disabled={!path || busy} onClick={() => wrap(async () => `Importados: ${(await api.importFolder(p.id, path)).papers.join(", ")}`)}>
              <FolderInput className="h-4 w-4" /> Importar
            </button>
          </div>
          <div className="mt-4 grid grid-cols-3 gap-2">
            <input className="input text-xs" value={paper} onChange={(e) => setPaper(e.target.value)} title="Carpeta del paper" />
            <select className="input text-xs" value={subdir} onChange={(e) => setSubdir(e.target.value)}>
              <option value="">Paper / raíz</option><option value="data">Datos</option><option value="supplements">Suplementos</option><option value="code">Código</option>
            </select>
            <input className="input text-xs" value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Descripción" />
          </div>
        </section>
        <section>
          <input ref={input} type="file" multiple className="hidden" onChange={(e) => { send(Array.from(e.target.files ?? [])); e.target.value = ""; }} />
          <button onClick={() => input.current?.click()} disabled={busy || !paper}
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); send(Array.from(e.dataTransfer.files)); }}
            className={`flex h-full min-h-[180px] w-full flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed transition ${drag ? "border-indigo-400 bg-indigo-50" : "border-slate-300 bg-white/60 hover:border-indigo-300 hover:bg-white"}`}>
            <span className={`flex h-12 w-12 items-center justify-center rounded-2xl ${drag ? "bg-indigo-600 text-white" : "bg-slate-900 text-white"}`}>{busy ? <Loader2 className="h-5 w-5 animate-spin" /> : <Upload className="h-5 w-5" />}</span>
            <span className="text-sm font-medium text-slate-700">Arrastra archivos aquí</span>
            <span className="text-xs text-slate-500">o haz clic para elegirlos · se guardan en <span className="font-mono">{paper}/{subdir || "."}</span></span>
          </button>
        </section>
      </div>
      {msg && <div className="card fade-up px-5 py-3 text-sm">{msg}</div>}

      <section>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="inline-flex rounded-xl bg-slate-100/80 p-1">
            <button onClick={() => setTab("src")} className={`tab ${tab === "src" ? "tab-active" : ""}`}>Fuentes · {sources.length}</button>
            <button onClick={() => setTab("out")} className={`tab ${tab === "out" ? "tab-active" : ""}`}>Salidas · {outputs.length}</button>
          </div>
          <input className="input w-64" placeholder="Filtrar archivos…" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        {!groups.length ? <Empty>Nada aquí todavía.</Empty> : (
          <div className="grid gap-4 lg:grid-cols-2">
            {groups.map(([g, fs]) => <FileGroup key={g} name={g} files={fs} />)}
          </div>
        )}
      </section>
    </div>
  );
}

function Mini({ label, value }: { label: string; value: React.ReactNode }) {
  return <div><div className="text-[11px] uppercase tracking-[0.1em] text-slate-400">{label}</div><div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div></div>;
}

function FileGroup({ name, files }: { name: string; files: F[] }) {
  const open = useViewer();
  const [all, setAll] = useState(false);
  const shown = all ? files : files.slice(0, 8);
  return (
    <div className="card fade-up p-4">
      <div className="mb-3 flex items-center justify-between">
        <span className="truncate text-sm font-semibold text-slate-800">{name}</span>
        <span className="text-[11px] text-slate-400">{files.length} archivos · {size(files.reduce((a, f) => a + f.bytes, 0))}</span>
      </div>
      <ul className="space-y-1">
        {shown.map((f) => {
          const k = KIND(f.path);
          const short = f.path.split("/").slice(2).join("/") || f.path;
          return (
            <li key={f.path}>
              <button onClick={() => open(f.path)} className="group flex w-full items-center gap-3 rounded-xl px-2 py-1.5 text-left transition hover:bg-slate-50">
                <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${k.color}`}><k.icon className="h-4 w-4" /></span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px] font-medium text-slate-700 group-hover:text-indigo-600">{short}</span>
                  <span className="text-[11px] text-slate-400">{k.label} · {size(f.bytes)}</span>
                </span>
                <ArrowUpRight className="h-4 w-4 shrink-0 text-slate-300 group-hover:text-indigo-500" />
              </button>
            </li>
          );
        })}
      </ul>
      {files.length > 8 && <button onClick={() => setAll((a) => !a)} className="mt-2 text-xs font-medium text-indigo-600 hover:underline">{all ? "ver menos" : `ver los ${files.length}`}</button>}
    </div>
  );
}

