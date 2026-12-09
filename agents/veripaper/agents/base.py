# VeriPaper — agents layer
# Copyright (c) 2026 Daniel Valdez <hello@daniel-valdez.com>. All rights reserved.
#
# Generic tool-using agent. The model answers in JSON every turn: either an
# action ({"tool", "args"}) or a final report. Kept deliberately simple — a
# loop, a transcript and a step cap — so it's easy to debug.

import json

from ..config import env_num
from ..context import PaperContext, Toolbox
from ..llm import BudgetExceeded

RULES = """Rules you must follow:
- You review a scientific paper. Your job is to check claims against evidence, and REDO the analysis when data allows (use run_python).
- Every piece of evidence must cite an exact location taken from tool results: file + page (+section/label) for pdfs, file/sheet + rows for tables, file + lines for code.
- Each evidence item needs a short VERBATIM quote (5-30 words, or the exact numbers/row) copied from that location. Quotes are machine-checked; invented quotes get the finding thrown out.
- Verdicts: "Verified" (evidence supports it, ideally reproduced), "Contradicted" (evidence or your reproduction disagrees — say by how much), "Cannot be assessed" (the needed data/code is missing or the check could not run). When unsure, say "Cannot be assessed". Never guess.
- Keep problems (things that are wrong) separate from missing information (things not reported).
- Be efficient: few, targeted tool calls."""

FINAL_SCHEMA = """Final report JSON:
{"final": {
  "assessments": [{"claim_id": int, "verdict": "Verified|Contradicted|Cannot be assessed", "confidence": "high|medium|low",
                   "rationale": str, "reproduction": str|null, "worker_id": str|null,
                   "evidence": [{"file": str, "page": int|null, "section": str|null, "label": str|null,
                                 "row_start": int|null, "row_end": int|null, "line_start": int|null, "line_end": int|null, "quote": str}]}],
  "data_code_checks": [{"item": str, "status": "verified|failed|not_run", "detail": str, "worker_id": str|null, "evidence": [...same shape...]}],
  "problems": [{"type": "documented_problem|missing_information", "description": str, "evidence": [...]}],
  "questions": [str]
}}"""


class Agent:
    def __init__(self, ctx: PaperContext, name, role, claims, focus="", max_steps=10):
        self.ctx = ctx
        self.name = name
        self.role = role
        self.claims = claims
        self.focus = focus
        self.max_steps = max_steps
        self.tools = Toolbox(ctx, name)
        self.transcript = []
        self.path = ctx.run_dir / "agents" / f"{name}.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def system(self):
        tools = "\n".join(f"- {d}" for d in Toolbox.DOCS.values())
        return (f"You are {self.name}, {self.role}\n\n{RULES}\n\nTools:\n{tools}\n\n"
                'Each turn reply with JSON: {"thought": str, "action": {"tool": str, "args": {...}}}  OR  the final report.\n'
                f"{FINAL_SCHEMA}")

    def brief(self):
        claims = "\n".join(f"[{c['id']}] {c['text']}  (stated at {c.get('cite', '?')})" for c in self.claims)
        return (f"Paper: {self.ctx.paper_id}\n\nFolder README:\n{self.ctx.readme()[:2500]}\n\n"
                f"Files:\n{self.ctx.files_brief()}\n\nTables/figures found:\n{self.ctx.captions_brief()[:3000]}\n\n"
                f"Automatic checks already run (deterministic, trust but re-check if relevant):\n{self.auto_brief()}\n\n"
                f"Claims assigned to you:\n{claims}\n\nYour focus: {self.focus}")

    def auto_brief(self):
        items = getattr(self.ctx, "auto_checks", [])
        rows = [f"- [{a['status']}] {a['item']}: {a['detail'][:220]}" for a in items if a["status"] != "not_run"]
        return "\n".join(rows[:25]) or "none"

    def _save(self, entry):
        self.transcript.append(entry)
        with open(self.path, "a") as f:
            f.write(json.dumps(entry, default=str, ensure_ascii=False) + "\n")

    def run(self):
        self.ctx.log.emit(self.name, "agent.start", msg=self.focus[:120], claims=[c["id"] for c in self.claims])
        brief = self.brief()
        steps = []  # (model turn, observation) pairs; old ones get compacted
        for step in range(self.max_steps):
            # wrap up early when the paper's budget is nearly spent, so the
            # work done so far still ends up in a report
            last = step == self.max_steps - 1 or self.ctx.budget.fraction_used() > env_num("VERIPAPER_AGENT_WRAPUP_AT", 0.8)
            prompt = self._prompt(brief, steps) + ("\n\nThis is your LAST turn: return the final report now." if last else "")
            try:
                r = self.ctx.llm.json(prompt, system=self.system(), tier="reasoning", reserve=last)
            except BudgetExceeded:
                self.ctx.log.emit(self.name, "budget", msg="budget exhausted, stopping")
                break
            except Exception as e:  # one bad turn shouldn't lose the whole agent
                self.ctx.log.emit(self.name, "agent.turn_error", msg=str(e)[:200])
                if last:
                    break
                steps.append(({"error": "previous turn failed"}, f"model error: {str(e)[:200]}. Continue or return the final report."))
                continue
            if r is None:
                break
            self._save({"step": step, "model": r})
            if "final" in r:
                self.ctx.log.emit(self.name, "agent.done", steps=step + 1)
                return self._tag(r["final"] or {})
            if last:
                break
            act = r.get("action") or {}
            obs = self.tools.call(act.get("tool", ""), act.get("args") or {})
            self._save({"step": step, "observation": obs[:2000]})
            steps.append((r, obs))
        self.ctx.log.emit(self.name, "agent.incomplete")
        return self._tag({"assessments": [], "data_code_checks": [], "problems": [], "questions": [], "incomplete": True})

    def _prompt(self, brief, steps, keep=4, old_chars=700):
        # recent observations in full, older ones shortened: long agent runs
        # otherwise resend the same table dumps every turn
        out = [brief]
        for i, (r, obs) in enumerate(steps):
            if i < len(steps) - keep and len(obs) > old_chars:
                obs = obs[:old_chars] + " …[older result shortened; re-run the tool if you need it]"
            out.append(f"# Step {i + 1}\nYou: {json.dumps(r, ensure_ascii=False)[:1500]}\nTool result: {obs}")
        return "\n\n".join(out)

    def _tag(self, final):
        for k in ("assessments", "data_code_checks", "problems"):
            for item in final.get(k, []) or []:
                item["agent"] = self.name
        final["workers"] = [w["id"] for w in self.tools.workers]
        return final
