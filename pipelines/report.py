"""Build the static operations dashboard from the dbt marts.

Reads ONLY the contracted mart layer (never raw/staging) and writes one self-contained HTML file
(no external requests, no CDN): data is embedded as JSON and rendered with inline SVG.
"""
from __future__ import annotations

import argparse
import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import duckdb

TEMPLATE = Path(__file__).parent / "dashboard_template.html"
MIN_WEEKLY_SAMPLE = 30  # hide weeks with too few observations (partial first/last weeks)


def _rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict[str, Any]]:
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def _json_default(o: Any) -> str:
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    raise TypeError(type(o))


def _complete_weeks(rows: list[dict[str, Any]], key: str, start: date, end: date) -> list[dict[str, Any]]:
    """Keep only weeks fully inside the observed period (a partial week looks like a false trend)."""
    return [r for r in rows if r[key] >= start and (r[key].toordinal() + 6) <= end.toordinal()]


def collect(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    kpi = _rows(con, """
        select count(*) as cases,
               count(*) filter (where is_full_cycle) * 1.0 / count(*) as full_cycle_rate,
               count(*) filter (where is_synthetic) * 1.0 / count(*) as synthetic_share,
               min(created_date) as period_start, max(created_date) as period_end,
               median(hours_to_closure) as median_hours_to_closure,
               sum(llm_cost_usd) as llm_cost_usd
        from marts.fct_cases""")[0]
    llm = _rows(con, """
        select count(*) as llm_calls,
               count(*) filter (where is_success) * 1.0 / count(*) as success_rate,
               quantile_cont(latency_ms, 0.5) filter (where is_success) as p50_latency_ms
        from marts.fct_llm_calls""")[0]
    start, end = kpi["period_start"], kpi["period_end"]
    weekly_models = _complete_weeks(_rows(con, f"""
            select cast(date_trunc('week', f.started_at) as date) as week, m.model,
                   count(*) as calls,
                   count(*) filter (where f.is_success) * 1.0 / count(*) as success_rate,
                   quantile_cont(f.latency_ms, 0.5) filter (where f.is_success) as p50_latency_ms
            from marts.fct_llm_calls f join marts.dim_model m using (model_key)
            group by 1, 2 having count(*) >= {MIN_WEEKLY_SAMPLE} order by 1, 2"""), "week", start, end)
    gate_weekly = _complete_weeks(_rows(con, f"""
            select week_start, checks, first_attempt_checks, first_attempt_rejection_rate, cases_abandoned_at_gate
            from marts.mart_gate_friction_weekly where first_attempt_checks >= {MIN_WEEKLY_SAMPLE // 2}
            order by week_start"""), "week_start", start, end)
    return {
        "meta": {"generated_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"), **kpi, **llm},
        "weekly_models": weekly_models,
        "funnel": _rows(con, """
            select 'Cases created' as label, count(*) as cases, 1 as ord from marts.fct_cases
            union all select 'D3 Containment', count(*) filter (where completed_d3), 2 from marts.fct_cases
            union all select 'D2/D4 Diagnosis', count(*) filter (where completed_d2), 3 from marts.fct_cases
            union all select 'D5/D6 Poka-Yoke', count(*) filter (where completed_d5), 4 from marts.fct_cases
            union all select 'D7/D8 Yokoten', count(*) filter (where completed_d7), 5 from marts.fct_cases
            order by ord"""),
        "gate_weekly": gate_weekly,
        "missing_fields": _rows(con, """
            select field_name, dimension, side, sum(times_missing) as times_missing
            from marts.mart_gate_missing_fields_weekly group by 1, 2, 3 order by 4 desc"""),
        "models": _rows(con, """
            select model, provider, first_seen_at, calls, success_rate, model_quality_failure_rate,
                   p50_latency_ms, p95_latency_ms, cost_per_successful_call_usd
            from marts.mart_model_comparison order by first_seen_at"""),
        "min_weekly_sample": MIN_WEEKLY_SAMPLE,
    }


def build(warehouse: Path, out: Path) -> Path:
    con = duckdb.connect(str(warehouse), read_only=True)
    try:
        data = collect(con)
    finally:
        con.close()
    payload = json.dumps(data, default=_json_default).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", payload)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--warehouse", default="warehouse/cda.duckdb")
    ap.add_argument("--out", default="reports/dashboard.html")
    a = ap.parse_args()
    print(f"wrote {build(Path(a.warehouse), Path(a.out))}")


if __name__ == "__main__":
    main()
