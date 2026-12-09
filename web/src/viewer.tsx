import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { marked } from "marked";
import DOMPurify from "dompurify";
import { ChevronDown, ChevronRight, Code2, Download, ExternalLink, Eye, X } from "lucide-react";
import { api } from "./api";

// One viewer for every file in a project. Opened from anywhere through
// useViewer().open(path); pdf/images render natively, json/jsonl/md/csv get a
// structured view with a raw toggle.

type Open = (path: string, opts?: { page?: number }) => void;
const Ctx = createContext<Open>(() => {});
export const useViewer = () => useContext(Ctx);

export function ViewerProvider({ project, children }: { project: string; children: ReactNode }) {
  const [file, setFile] = useState<{ path: string; page?: number } | null>(null);
  const open = useCallback<Open>((path, opts) => setFile({ path, page: opts?.page }), []);
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && setFile(null);
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, []);
  return (
    <Ctx.Provider value={open}>
      {children}
      {file && <Viewer project={project} path={file.path} page={file.page} onClose={() => setFile(null)} />}
    </Ctx.Provider>
  );
}

const ext = (p: string) => p.split(".").pop()?.toLowerCase() ?? "";
const STRUCTURED = ["json", "jsonl", "md", "csv", "tsv"];

function Viewer({ project, path, page, onClose }: { project: string; path: string; page?: number; onClose: () => void }) {
  const e = ext(path);
  const url = api.fileUrl(project, path);
  const binary = ["pdf", "png", "jpg", "jpeg", "svg", "gif"].includes(e);
  const [text, setText] = useState<string | null>(null);
  const [mode, setMode] = useState<"pretty" | "raw">(STRUCTURED.includes(e) ? "pretty" : "raw");
  useEffect(() => { if (!binary) api.text(project, path).then((t) => setText(t ?? "(no se pudo leer el archivo)")); }, [project, path, binary]);

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/30 backdrop-blur-[2px]" onMouseDown={onClose}>
      <div className="fade-up flex h-full w-full max-w-5xl flex-col bg-white shadow-2xl" onMouseDown={(ev) => ev.stopPropagation()}>
        <header className="flex items-center justify-between gap-3 border-b border-slate-200 px-5 py-3">
          <div className="min-w-0">
            <div className="label">{e || "archivo"}</div>
            <div className="truncate font-mono text-sm text-slate-800">{path}</div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {STRUCTURED.includes(e) && (
              <div className="inline-flex rounded-lg bg-slate-100 p-0.5 text-xs">
                <button onClick={() => setMode("pretty")} className={`tab inline-flex items-center gap-1 py-1 ${mode === "pretty" ? "tab-active" : ""}`}><Eye className="h-3.5 w-3.5" /> Vista</button>
                <button onClick={() => setMode("raw")} className={`tab inline-flex items-center gap-1 py-1 ${mode === "raw" ? "tab-active" : ""}`}><Code2 className="h-3.5 w-3.5" /> Raw</button>
              </div>
            )}
            <a className="btn-ghost px-2 py-1.5" href={url} target="_blank" rel="noreferrer" title="Abrir en pestaña"><ExternalLink className="h-4 w-4" /></a>
            <a className="btn-ghost px-2 py-1.5" href={url} download title="Descargar"><Download className="h-4 w-4" /></a>
            <button className="btn-ghost px-2 py-1.5" onClick={onClose} title="Cerrar (Esc)"><X className="h-4 w-4" /></button>
          </div>
        </header>
        <div className="scroll-thin min-h-0 flex-1 overflow-auto">
          {e === "pdf" ? <iframe title={path} src={url + (page ? `#page=${page}` : "")} className="h-full w-full" />
            : binary ? <div className="flex h-full items-center justify-center bg-slate-50 p-6"><img src={url} alt={path} className="max-h-full max-w-full rounded-lg shadow" /></div>
            : text === null ? <div className="p-6 text-sm text-slate-400">Cargando…</div>
            : mode === "raw" ? <Raw text={text} />
            : <Pretty kind={e} text={text} />}
        </div>
      </div>
    </div>
  );
}

function Raw({ text }: { text: string }) {
  const lines = text.split("\n");
  return (
    <pre className="min-h-full bg-slate-950 p-4 font-mono text-[12px] leading-5 text-slate-200">
      {lines.map((l, i) => (
        <div key={i} className="flex"><span className="w-12 shrink-0 select-none pr-4 text-right text-slate-600">{i + 1}</span><span className="whitespace-pre-wrap break-all">{l}</span></div>
      ))}
    </pre>
  );
}

function Pretty({ kind, text }: { kind: string; text: string }) {
  if (kind === "md") return <MarkdownView text={text} />;
  if (kind === "csv" || kind === "tsv") return <CsvView text={text} sep={kind === "tsv" ? "\t" : ","} />;
  if (kind === "jsonl") return <JsonlView text={text} />;
  try { return <div className="p-5"><JsonTree value={JSON.parse(text)} depth={0} open /></div>; } catch { return <Raw text={text} />; }
}

export function MarkdownView({ text }: { text: string }) {
  const html = useMemo(() => DOMPurify.sanitize(marked.parse(text, { async: false }) as string), [text]);
  return <article className="md mx-auto max-w-3xl px-8 py-8" dangerouslySetInnerHTML={{ __html: html }} />;
}

function CsvView({ text, sep }: { text: string; sep: string }) {
  const rows = useMemo(() => parseCsv(text, sep).slice(0, 2000), [text, sep]);
  if (!rows.length) return <Raw text={text} />;
  return (
    <table className="w-full border-collapse text-xs">
      <thead className="sticky top-0 bg-slate-50"><tr><th className="border-b border-slate-200 px-2 py-2 text-right font-normal text-slate-400">#</th>{rows[0].map((c, i) => <th key={i} className="border-b border-slate-200 px-3 py-2 text-left font-semibold text-slate-700">{c}</th>)}</tr></thead>
      <tbody>{rows.slice(1).map((r, i) => <tr key={i} className="odd:bg-white even:bg-slate-50/50 hover:bg-indigo-50/40"><td className="px-2 py-1.5 text-right font-mono text-slate-400">{i + 2}</td>{r.map((c, j) => <td key={j} className={`px-3 py-1.5 ${/^-?\d+(\.\d+)?$/.test(c) ? "text-right font-mono tabular-nums" : ""}`}>{c}</td>)}</tr>)}</tbody>
    </table>
  );
}

function parseCsv(t: string, sep: string) {
  const out: string[][] = [];
  let row: string[] = [], cur = "", q = false;
  for (let i = 0; i < t.length; i++) {
    const ch = t[i];
    if (q) { if (ch === '"' && t[i + 1] === '"') { cur += '"'; i++; } else if (ch === '"') q = false; else cur += ch; }
    else if (ch === '"') q = true;
    else if (ch === sep) { row.push(cur); cur = ""; }
    else if (ch === "\n") { row.push(cur); out.push(row); row = []; cur = ""; }
    else if (ch !== "\r") cur += ch;
  }
  if (cur || row.length) { row.push(cur); out.push(row); }
  return out;
}

/** jsonl: agent transcripts get a step timeline, anything else one tree per line. */
function JsonlView({ text }: { text: string }) {
  const rows = useMemo(() => text.split("\n").filter((l) => l.trim()).map((l) => { try { return JSON.parse(l); } catch { return { raw: l }; } }), [text]);
  const transcript = rows.some((r) => "step" in r && ("model" in r || "observation" in r));
  if (transcript) return <Transcript rows={rows} />;
  return <div className="divide-y divide-slate-100">{rows.map((r, i) => <div key={i} className="px-5 py-2"><JsonTree value={r} depth={0} /></div>)}</div>;
}

export function Transcript({ rows }: { rows: any[] }) {
  return (
    <ol className="relative mx-auto max-w-3xl space-y-4 px-6 py-6">
      <span className="absolute bottom-6 left-[35px] top-6 w-px bg-slate-200" />
      {rows.map((r, i) => {
        const m = r.model;
        const final = m && "final" in m;
        const obs = "observation" in r;
        return (
          <li key={i} className="relative pl-10">
            <span className={`absolute left-[29px] top-1.5 h-3 w-3 rounded-full ring-4 ring-white ${final ? "bg-emerald-500" : obs ? "bg-slate-300" : "bg-indigo-500"}`} />
            <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Paso {r.step + 1} · {final ? "informe final" : obs ? "resultado de la herramienta" : "decisión"}</div>
            {m && m.thought && <p className="mt-1 text-sm leading-relaxed text-slate-700">{m.thought}</p>}
            {m && m.action && (
              <div className="mt-2 rounded-xl border border-indigo-100 bg-indigo-50/60 p-3">
                <div className="font-mono text-xs font-semibold text-indigo-700">{m.action.tool}()</div>
                <div className="mt-1"><JsonTree value={m.action.args} depth={1} open /></div>
              </div>
            )}
            {final && <div className="mt-2 rounded-xl border border-emerald-100 bg-emerald-50/50 p-3"><JsonTree value={m.final} depth={0} open /></div>}
            {obs && <ObsBlock text={r.observation} />}
          </li>
        );
      })}
    </ol>
  );
}

function ObsBlock({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  let parsed: unknown = null;
  try { parsed = JSON.parse(text); } catch { /* truncated */ }
  return (
    <div className="mt-1 rounded-xl border border-slate-200 bg-slate-50">
      <button className="flex w-full items-center gap-1 px-3 py-2 text-left text-xs text-slate-600" onClick={() => setOpen((o) => !o)}>
        {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />} {text.length.toLocaleString()} caracteres
        {!open && <span className="ml-2 truncate font-mono text-slate-400">{text.slice(0, 110)}</span>}
      </button>
      {open && <div className="border-t border-slate-200 p-3">{parsed !== null ? <JsonTree value={parsed} depth={0} open /> : <pre className="whitespace-pre-wrap font-mono text-[11px]">{text}</pre>}</div>}
    </div>
  );
}

/** Collapsible JSON tree. */
export function JsonTree({ value, depth, open: initOpen, name }: { value: unknown; depth: number; open?: boolean; name?: string }) {
  const [open, setOpen] = useState(initOpen ?? depth < 2);
  const key = name !== undefined ? <span className="text-slate-500">{name}: </span> : null;
  if (value === null || typeof value !== "object") {
    const cls = typeof value === "string" ? "text-emerald-700" : typeof value === "number" ? "text-sky-700" : typeof value === "boolean" ? "text-violet-700" : "text-slate-400";
    const s = typeof value === "string" ? `"${value}"` : String(value);
    return <div className="font-mono text-[12px] leading-5">{key}<span className={`${cls} whitespace-pre-wrap break-words`}>{s}</span></div>;
  }
  const arr = Array.isArray(value);
  const entries = arr ? (value as unknown[]).map((v, i) => [String(i), v] as const) : Object.entries(value as Record<string, unknown>);
  return (
    <div className="font-mono text-[12px] leading-5">
      <button className="inline-flex items-center text-left hover:text-indigo-600" onClick={() => setOpen((o) => !o)}>
        {open ? <ChevronDown className="h-3 w-3 text-slate-400" /> : <ChevronRight className="h-3 w-3 text-slate-400" />}
        {key}<span className="text-slate-400">{arr ? `[${entries.length}]` : `{${entries.length}}`}</span>
      </button>
      {open && <div className="ml-[5px] border-l border-slate-200 pl-3">{entries.map(([k, v]) => <JsonTree key={k} name={k} value={v} depth={depth + 1} />)}</div>}
    </div>
  );
}
