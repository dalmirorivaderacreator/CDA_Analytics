"""Synthetic operational data generator for the CDA analytics platform.

Why: the live app has few real events, but analytics engineering needs volume, seasonality and
realistic failure modes to exercise models and tests. The generator writes a SQLite database with
EXACTLY the same schema as the production app (it reuses `app.db.Base`), so the loader and dbt
treat it like any other source system (`source_system = 'synthetic'`).

Embedded behaviours (so analysts have something real to find):
- adoption growth over the period, weekday seasonality, night-shift incident peaks
- 5 "incident spike" days with 4x volume and 4x rate-limit probability
- a model migration (llama-3.3-70b-versatile -> openai/gpt-oss-120b) at ~55% of the period:
  slower, reasoning-heavy model; fewer schema violations; more rate limits
- the IS / IS NOT gate rejects ~35-45% of first attempts, trending down as operators learn
- funnel drop-off between the 4 phases; UI users retry failed requests

Deterministic: same (seed, args) -> identical output.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine

from app.db import Base

D3, D2, D5, D7 = "D3_CONTAINMENT", "D2_D4_DIAGNOSIS", "D5_D6_POKA_YOKE", "D7_D8_YOKOTEN"
PHASE_CALLS = {
    D3: ["D3_containment"],
    D2: ["D4_root_cause"],
    D5: ["D5_design", "D6_audit"],
    D7: ["D7_concept_map"],
}
# next phase, continuation probability, median gap in minutes
NEXT = {D3: (D2, 0.72, 25), D2: (D5, 0.66, 40), D5: (D7, 0.58, 180), D7: (None, 0.0, 0)}

MODEL_OLD, MODEL_NEW = "llama-3.3-70b-versatile", "openai/gpt-oss-120b"
LATENCY_S = {  # median seconds per call
    MODEL_OLD: {"D3_containment": 1.4, "D4_root_cause": 2.2, "D5_design": 3.0, "D6_audit": 3.5, "D7_concept_map": 5.0},
    MODEL_NEW: {"D3_containment": 2.2, "D4_root_cause": 7.0, "D5_design": 9.0, "D6_audit": 11.0, "D7_concept_map": 25.0},
}
RATE_LIMIT_P = {MODEL_OLD: 0.03, MODEL_NEW: 0.05}
SCHEMA_VIOLATION_P = {MODEL_OLD: 0.04, MODEL_NEW: 0.02}
PURPOSE_RISK = {"D5_design": 1.5, "D7_concept_map": 2.0}  # structurally complex outputs fail more
TOKENS = {  # (prompt mean, completion mean)
    "D3_containment": (350, 400), "D4_root_cause": (700, 600), "D5_design": (1200, 1100),
    "D6_audit": (2200, 1500), "D7_concept_map": (3200, 1800),
}
OUTCOME_STATUS = {"success": 200, "rate_limited": 429, "connection_error": 503}  # else 502

GATE_FIELDS = {
    "is_not_where": 3.0, "is_not_when": 3.0, "is_not_how_much": 2.5, "is_not_what": 2.0,
    "is_how_much": 1.5, "is_when": 1.0, "is_where": 0.8, "is_what": 0.5,
}
HOUR_WEIGHTS = [3, 4, 4, 3, 2, 2, 3, 5, 8, 10, 10, 9, 7, 7, 8, 8, 7, 6, 5, 4, 3, 3, 3, 3]  # night peak + office hours
WEEKDAY_FACTOR = [1.2, 1.25, 1.2, 1.15, 1.0, 0.5, 0.45]  # Mon..Sun


def _poisson(rng: random.Random, lam: float) -> int:
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def _fmt(ts: datetime) -> str:
    return ts.strftime("%Y-%m-%d %H:%M:%S.%f")  # same text format SQLAlchemy writes to SQLite


class Simulator:
    def __init__(self, seed: int, days: int, n_cases: int, end_date: date):
        self.rng = random.Random(seed)
        self.days, self.n_cases = days, n_cases
        self.start = end_date - timedelta(days=days - 1)
        self.horizon = datetime.combine(end_date + timedelta(days=1), datetime.min.time())
        self.migration_day = self.start + timedelta(days=int(days * 0.55))
        self.spike_days = set(self.rng.sample([self.start + timedelta(i) for i in range(20, days)], 5))
        self.cases: list[dict] = []
        self.requests: list[dict] = []
        self.calls: list[dict] = []
        self.gates: list[dict] = []

    # ---------- helpers ----------
    def _lognormal(self, median: float, sigma: float) -> float:
        return median * math.exp(self.rng.gauss(0, sigma))

    def _model(self, d: date) -> str:
        return MODEL_OLD if d < self.migration_day else MODEL_NEW

    def _gate_fail_p(self, d: date) -> float:
        progress = (d - self.start).days / max(self.days - 1, 1)
        return 0.45 - 0.15 * progress  # operators learn the matrix

    def _missing_fields(self) -> list[str]:
        k = self.rng.choices([1, 2, 3, 4, 5, 8], weights=[50, 25, 10, 5, 3, 7])[0]
        if k == 8:
            return list(GATE_FIELDS)
        pool = dict(GATE_FIELDS)
        chosen = []
        for _ in range(k):
            f = self.rng.choices(list(pool), weights=list(pool.values()))[0]
            chosen.append(f)
            pool.pop(f)
        return sorted(chosen)

    # ---------- one LLM call (after retries) ----------
    def _call(self, purpose: str, d: date, t: datetime, spike: bool) -> dict:
        model = self._model(d)
        rl_p = RATE_LIMIT_P[model] * (4 if spike else 1)
        latency = self._lognormal(LATENCY_S[model][purpose], 0.35)
        attempts, outcome, p = 1, "success", rl_p
        while self.rng.random() < p:
            if attempts == 3:  # max_retries=2 -> 3 attempts, then give up
                outcome = "rate_limited"
                break
            attempts += 1
            latency += 2 ** (attempts - 2) + 0.3  # backoff sleep + wasted round trip
            p = min(0.6, rl_p * 6)
        if outcome == "success":
            r = self.rng.random()
            sv = SCHEMA_VIOLATION_P[model] * PURPOSE_RISK.get(purpose, 1.0)
            if r < 0.003:
                outcome, latency = "connection_error", 60.0 * attempts
            elif r < 0.006:
                outcome, latency = "provider_error", 0.6
            elif r < 0.011:
                outcome = "invalid_json"
            elif r < 0.011 + sv:
                outcome = "schema_violation"
            elif purpose == "D6_audit" and r < 0.011 + sv + 0.01:
                outcome = "semantic_violation"
        has_tokens = outcome not in ("rate_limited", "connection_error", "provider_error")
        pm, cm = TOKENS[purpose]
        factor = 1.8 if model == MODEL_NEW else 1.0  # reasoning tokens count as completion
        prompt = int(pm * math.exp(self.rng.gauss(0, 0.25))) if has_tokens else None
        completion = int(cm * factor * math.exp(self.rng.gauss(0, 0.25))) if has_tokens else None
        return {
            "purpose": purpose, "model": model, "started_at": t, "latency_ms": int(latency * 1000),
            "attempts": attempts, "outcome": outcome, "http_status": OUTCOME_STATUS.get(outcome, 502),
            "prompt_tokens": prompt, "completion_tokens": completion,
            "total_tokens": (prompt + completion) if has_tokens else None,
        }

    # ---------- one phase (with gate and operator retries) ----------
    def _run_phase(self, case_id: str, phase: str, t: datetime) -> tuple[bool, datetime]:
        rng = self.rng
        ui_retries = 0
        gate_attempts = 0
        while True:
            spike = t.date() in self.spike_days
            if phase == D2:
                if rng.random() < (self._gate_fail_p(t.date()) if gate_attempts == 0 else 0.25):
                    dur = int(rng.uniform(3, 25))
                    end = t + timedelta(milliseconds=dur)
                    missing = self._missing_fields()
                    self.gates.append({"case_id": case_id, "checked_at": end, "passed": 0, "missing": missing})
                    self.requests.append({"case_id": case_id, "phase": phase, "http_status": 422, "duration_ms": dur, "created_at": end})
                    gate_attempts += 1
                    if gate_attempts >= 4 or rng.random() < 0.12:
                        return False, end  # operator gives up at the gate
                    t = end + timedelta(seconds=rng.uniform(30, 300))
                    continue
                gate_pass_pending = True
            else:
                gate_pass_pending = False

            cursor, status, ok = t, 200, True
            for purpose in PHASE_CALLS[phase]:
                call = self._call(purpose, cursor.date(), cursor, spike)
                call.update(case_id=case_id, phase=phase)
                self.calls.append(call)
                cursor += timedelta(milliseconds=call["latency_ms"])
                if call["outcome"] != "success":
                    ok, status = False, call["http_status"]
                    break
            end = cursor + timedelta(milliseconds=int(rng.uniform(5, 40)))
            if gate_pass_pending:
                self.gates.append({"case_id": case_id, "checked_at": end, "passed": 1, "missing": []})
            self.requests.append({"case_id": case_id, "phase": phase, "http_status": status,
                                  "duration_ms": int((end - t).total_seconds() * 1000), "created_at": end})
            if ok:
                return True, end
            ui_retries += 1
            if ui_retries > 2 or rng.random() > 0.65:
                return False, end
            t = end + timedelta(seconds=rng.uniform(20, 90))

    # ---------- whole dataset ----------
    def run(self) -> None:
        rng = self.rng
        day_list = [self.start + timedelta(i) for i in range(self.days)]
        weights = []
        for i, d in enumerate(day_list):
            trend = 0.5 + 1.0 * i / max(self.days - 1, 1)
            weights.append(trend * WEEKDAY_FACTOR[d.weekday()] * (4 if d in self.spike_days else 1))
        total_w = sum(weights)
        for i, d in enumerate(day_list):
            n = _poisson(rng, self.n_cases * weights[i] / total_w)
            api_share = 0.2 + 0.3 * i / max(self.days - 1, 1)
            for _ in range(n):
                hour = rng.choices(range(24), weights=HOUR_WEIGHTS)[0]
                created = datetime.combine(d, datetime.min.time()) + timedelta(
                    hours=hour, minutes=rng.randrange(60), seconds=rng.randrange(60), microseconds=rng.randrange(10**6)
                )
                case_id = str(__import__("uuid").UUID(int=rng.getrandbits(128), version=4))
                self.cases.append({"case_id": case_id, "created_at": created,
                                   "channel": "api" if rng.random() < api_share else "ui"})
                cur = D3 if rng.random() < 0.88 else D2
                t = created
                while cur:
                    ok, t = self._run_phase(case_id, cur, t)
                    nxt, p, gap_min = NEXT[cur]
                    if not ok or nxt is None or rng.random() >= p:
                        break
                    t += timedelta(minutes=self._lognormal(gap_min, 0.6))
                    if t >= self.horizon:
                        break
                    cur = nxt

    # ---------- persistence ----------
    def write(self, path: Path) -> dict[str, int]:
        if path.exists():
            path.unlink()
        path.parent.mkdir(parents=True, exist_ok=True)
        Base.metadata.create_all(create_engine(f"sqlite:///{path}"))
        con = sqlite3.connect(path)
        self.cases.sort(key=lambda r: r["created_at"])
        self.requests.sort(key=lambda r: r["created_at"])
        self.calls.sort(key=lambda r: r["started_at"])
        self.gates.sort(key=lambda r: r["checked_at"])
        con.executemany("insert into cases (case_id, created_at, channel) values (?,?,?)",
                        [(r["case_id"], _fmt(r["created_at"]), r["channel"]) for r in self.cases])
        con.executemany(
            "insert into api_requests (case_id, phase, http_status, duration_ms, created_at) values (?,?,?,?,?)",
            [(r["case_id"], r["phase"], r["http_status"], r["duration_ms"], _fmt(r["created_at"])) for r in self.requests])
        con.executemany(
            "insert into llm_calls (case_id, phase, purpose, model, started_at, latency_ms, attempts, outcome, "
            "http_status, prompt_tokens, completion_tokens, total_tokens) values (?,?,?,?,?,?,?,?,?,?,?,?)",
            [(r["case_id"], r["phase"], r["purpose"], r["model"], _fmt(r["started_at"]), r["latency_ms"], r["attempts"],
              r["outcome"], r["http_status"], r["prompt_tokens"], r["completion_tokens"], r["total_tokens"]) for r in self.calls])
        con.executemany(
            "insert into gate_checks (case_id, checked_at, passed, n_missing, missing_fields) values (?,?,?,?,?)",
            [(r["case_id"], _fmt(r["checked_at"]), r["passed"], len(r["missing"]), json.dumps(r["missing"])) for r in self.gates])
        con.commit()
        con.close()
        return {"cases": len(self.cases), "api_requests": len(self.requests),
                "llm_calls": len(self.calls), "gate_checks": len(self.gates)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="warehouse/synthetic_source.db")
    ap.add_argument("--cases", type=int, default=3000)
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--end-date", default="2026-11-30", help="last day of the period (ISO date)")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    sim = Simulator(a.seed, a.days, a.cases, date.fromisoformat(a.end_date))
    sim.run()
    counts = sim.write(Path(a.out))
    print(f"wrote {a.out}: " + ", ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
