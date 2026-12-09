import { ReactNode } from "react";
import { Evidence } from "./api";
import { useViewer } from "./viewer";

export function Card({ title, subtitle, action, children, className = "", pad = true }: { title?: ReactNode; subtitle?: ReactNode; action?: ReactNode; children: ReactNode; className?: string; pad?: boolean }) {
  return (
    <section className={`card fade-up ${className}`}>
      {title && (
        <header className="flex items-start justify-between gap-4 px-5 pb-1 pt-4">
          <div>
            <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
            {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      <div className={pad ? "p-5" : ""}>{children}</div>
    </section>
  );
}

export function Kpi({ label, value, hint, accent = "slate", icon }: { label: string; value: ReactNode; hint?: ReactNode; accent?: "slate" | "green" | "red" | "amber" | "indigo"; icon?: ReactNode }) {
  const c = { slate: "text-slate-900", green: "text-emerald-600", red: "text-rose-600", amber: "text-amber-600", indigo: "text-indigo-600" }[accent];
  const bar = { slate: "bg-slate-300", green: "bg-emerald-500", red: "bg-rose-500", amber: "bg-amber-500", indigo: "bg-indigo-500" }[accent];
  return (
    <div className="card fade-up relative overflow-hidden px-5 py-4">
      <span className={`absolute inset-x-0 top-0 h-0.5 ${bar}`} />
      <div className="flex items-center justify-between"><span className="label">{label}</span><span className="text-slate-400">{icon}</span></div>
      <div className={`mt-2 text-[28px] font-semibold leading-none tracking-tight tabular-nums ${c}`}>{value}</div>
      {hint && <div className="mt-1.5 text-xs text-slate-500">{hint}</div>}
    </div>
  );
}

const TONES: Record<string, string> = {
  green: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  red: "bg-rose-50 text-rose-700 ring-rose-600/20",
  amber: "bg-amber-50 text-amber-800 ring-amber-600/20",
  indigo: "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
  sky: "bg-sky-50 text-sky-700 ring-sky-600/20",
  violet: "bg-violet-50 text-violet-700 ring-violet-600/20",
  slate: "bg-slate-100 text-slate-600 ring-slate-500/20",
};

const AUTO: Record<string, string> = {
  Verified: "green", verified: "green", reported: "green", low: "green", high: "green", reproduced: "green", Accept: "green",
  Contradicted: "red", failed: "red", not_reported: "red", Reject: "red", "not reproduced": "red",
  "Cannot be assessed": "slate", not_run: "slate", unclear: "slate", insufficient: "slate", "Not determined": "slate", "not attempted": "slate",
  partially: "amber", some_concerns: "amber", moderate: "amber", "partially reproduced": "amber", "Major revision": "amber",
  "Minor revision": "indigo", "very low": "red",
};

export function Badge({ children, tone, dot }: { children: ReactNode; tone?: string; dot?: boolean }) {
  const t = TONES[tone ?? AUTO[String(children)] ?? "slate"] ?? TONES.slate;
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${t}`}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}

/** risk of bias needs its own mapping: "high" is bad there */
export function RobBadge({ j }: { j: string }) {
  const tone = j === "low" ? "green" : j === "high" ? "red" : j === "some_concerns" ? "amber" : "slate";
  return <Badge tone={tone} dot>{j.replace("_", " ")}</Badge>;
}

export function citeText(e: Evidence) {
  let s = e.file;
  if (e.page) s += ` p.${e.page}`;
  if (e.section) s += ` §${e.section}`;
  if (e.label) s += ` ${e.label}`;
  if (e.row_start) s += e.row_end && e.row_end !== e.row_start ? ` rows ${e.row_start}-${e.row_end}` : ` row ${e.row_start}`;
  if (e.line_start) s += e.line_end && e.line_end !== e.line_start ? ` L${e.line_start}-L${e.line_end}` : ` L${e.line_start}`;
  return s;
}

/** Clickable citation: opens the source in the in-app viewer (pdfs at the cited page). */
export function Cite({ paper, e }: { project?: string; paper: string; e: Evidence }) {
  const open = useViewer();
  return (
    <figure className="mt-2 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2">
      <blockquote className="text-[13px] leading-relaxed text-slate-700">“{e.quote}”</blockquote>
      <figcaption className="mt-1 flex flex-wrap items-center gap-2 text-[11px]">
        <button onClick={() => open(`files/${paper}/${e.file}`, { page: e.page ?? undefined })} className="font-mono text-indigo-600 hover:underline">{citeText(e)}</button>
        {e.verified && <span className="rounded bg-emerald-50 px-1.5 py-px font-medium text-emerald-700">cita {e.verified}</span>}
      </figcaption>
    </figure>
  );
}

export function Empty({ children, icon }: { children: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-slate-200 px-6 py-10 text-center text-sm text-slate-500">
      {icon && <div className="text-slate-300">{icon}</div>}
      {children}
    </div>
  );
}

/** Donut of verdict counts. */
export function Donut({ parts, size = 132, label }: { parts: { value: number; color: string; name: string }[]; size?: number; label?: ReactNode }) {
  const total = parts.reduce((a, p) => a + p.value, 0);
  const r = 52, c = 2 * Math.PI * r;
  let off = 0;
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg viewBox="0 0 132 132" className="-rotate-90">
        <circle cx="66" cy="66" r={r} fill="none" stroke="#eef0f4" strokeWidth="14" />
        {total > 0 && parts.map((p) => {
          const len = (p.value / total) * c;
          const el = <circle key={p.name} cx="66" cy="66" r={r} fill="none" stroke={p.color} strokeWidth="14" strokeDasharray={`${Math.max(len - 2, 0)} ${c}`} strokeDashoffset={-off} strokeLinecap="round" />;
          off += len;
          return el;
        })}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">{label}</div>
    </div>
  );
}

/** Horizontal stacked bar. */
export function Stack({ parts }: { parts: { value: number; color: string; name: string }[] }) {
  const total = parts.reduce((a, p) => a + p.value, 0) || 1;
  return (
    <div className="flex h-2 w-full overflow-hidden rounded-full bg-slate-100">
      {parts.map((p) => p.value > 0 && <div key={p.name} title={`${p.name}: ${p.value}`} style={{ width: `${(100 * p.value) / total}%`, background: p.color }} />)}
    </div>
  );
}

export const VERDICT_COLORS = { Verified: "#10b981", Contradicted: "#f43f5e", "Cannot be assessed": "#cbd5e1" };

export function Meter({ value, max = 100, color = "#6366f1" }: { value: number; max?: number; color?: string }) {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
      <div className="h-full rounded-full transition-all" style={{ width: `${Math.min(100, (100 * value) / max)}%`, background: color }} />
    </div>
  );
}

const CERT = ["insufficient", "very low", "low", "moderate", "high"];
export function Certainty({ level }: { level: string }) {
  const n = Math.max(0, CERT.indexOf(level));
  const col = n >= 4 ? "bg-emerald-500" : n === 3 ? "bg-lime-500" : n === 2 ? "bg-amber-500" : n === 1 ? "bg-rose-400" : "bg-slate-300";
  return (
    <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-slate-600" title="Certeza de la evidencia (estilo GRADE)">
      <span className="flex gap-0.5">{[1, 2, 3, 4].map((i) => <span key={i} className={`h-2.5 w-1.5 rounded-sm ${i <= n ? col : "bg-slate-200"}`} />)}</span>
      certeza {level}
    </span>
  );
}
