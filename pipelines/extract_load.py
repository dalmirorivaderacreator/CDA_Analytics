"""Extract & load operational tables into the DuckDB warehouse (`raw` schema).

- Source: any SQLite database with the CDA app schema (the live app DB or the synthetic one).
- Incremental + idempotent: watermark on `id` (or `created_at` for cases) plus
  `INSERT OR IGNORE` on the (source_system, key) primary key, so re-running never duplicates.
- Multi-source: every row is tagged with `source_system`, so real and synthetic data coexist.
- Privacy: `phase_records` (payloads) is deliberately NOT loaded.
- Observability: every run appends to `raw._load_log`.
"""
from __future__ import annotations

import argparse
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb

Row = tuple[Any, ...]


def _ts(v: Any) -> datetime | None:
    if v is None:
        return None
    dt = datetime.fromisoformat(v) if isinstance(v, str) else v
    return dt.astimezone(UTC).replace(tzinfo=None) if dt.tzinfo else dt


@dataclass(frozen=True)
class TableSpec:
    name: str
    ddl: str
    columns: tuple[str, ...]            # source column order (without source_system)
    key: str                            # incremental key in the source
    key_is_timestamp: bool = False
    converters: tuple[tuple[str, Callable[[Any], Any]], ...] = ()


_META = "_loaded_at timestamp not null default current_timestamp"

TABLES: tuple[TableSpec, ...] = (
    TableSpec(
        "cases",
        f"create table if not exists raw.cases (source_system varchar not null, case_id varchar not null, "
        f"created_at timestamp not null, channel varchar, {_META}, primary key (source_system, case_id))",
        ("case_id", "created_at", "channel"), "created_at", True, (("created_at", _ts),),
    ),
    TableSpec(
        "api_requests",
        f"create table if not exists raw.api_requests (source_system varchar not null, id bigint not null, "
        f"case_id varchar not null, phase varchar not null, http_status integer not null, duration_ms integer not null, "
        f"created_at timestamp not null, {_META}, primary key (source_system, id))",
        ("id", "case_id", "phase", "http_status", "duration_ms", "created_at"), "id", False, (("created_at", _ts),),
    ),
    TableSpec(
        "llm_calls",
        f"create table if not exists raw.llm_calls (source_system varchar not null, id bigint not null, "
        f"case_id varchar not null, phase varchar not null, purpose varchar not null, model varchar not null, "
        f"started_at timestamp not null, latency_ms integer not null, attempts integer not null, outcome varchar not null, "
        f"http_status integer, prompt_tokens integer, completion_tokens integer, total_tokens integer, {_META}, "
        f"primary key (source_system, id))",
        ("id", "case_id", "phase", "purpose", "model", "started_at", "latency_ms", "attempts", "outcome",
         "http_status", "prompt_tokens", "completion_tokens", "total_tokens"),
        "id", False, (("started_at", _ts),),
    ),
    TableSpec(
        "gate_checks",
        f"create table if not exists raw.gate_checks (source_system varchar not null, id bigint not null, "
        f"case_id varchar not null, checked_at timestamp not null, passed boolean not null, n_missing integer not null, "
        f"missing_fields varchar, {_META}, primary key (source_system, id))",
        ("id", "case_id", "checked_at", "passed", "n_missing", "missing_fields"), "id", False,
        (("checked_at", _ts), ("passed", bool)),
    ),
)

LOAD_LOG_DDL = (
    "create table if not exists raw._load_log (source_system varchar, table_name varchar, "
    "loaded_at timestamp, rows_read bigint, rows_inserted bigint)"
)


def _watermark(con: duckdb.DuckDBPyConnection, spec: TableSpec, source: str) -> Any:
    v = con.execute(f"select max({spec.key}) from raw.{spec.name} where source_system = ?", [source]).fetchone()[0]
    if v is None:
        return None
    return v.strftime("%Y-%m-%d %H:%M:%S.%f") if spec.key_is_timestamp else v


def load_table(con: duckdb.DuckDBPyConnection, src: sqlite3.Connection, spec: TableSpec,
               source_name: str, full_refresh: bool, batch: int = 5000) -> tuple[int, int]:
    con.execute(spec.ddl)
    if full_refresh:
        con.execute(f"delete from raw.{spec.name} where source_system = ?", [source_name])
    wm = _watermark(con, spec, source_name)
    cols = ", ".join(spec.columns)
    cmp_op = ">=" if spec.key_is_timestamp else ">"  # timestamp watermark is re-read; PK makes it safe
    sql = f"select {cols} from {spec.name}" + (f" where {spec.key} {cmp_op} ?" if wm is not None else "") + f" order by {spec.key}"
    cur = src.execute(sql, (wm,) if wm is not None else ())
    idx = {c: i for i, c in enumerate(spec.columns)}
    convs = [(idx[c], fn) for c, fn in spec.converters]
    insert = (f"insert or ignore into raw.{spec.name} (source_system, {cols}) "
              f"values (?{', ?' * len(spec.columns)})")
    before = con.execute(f"select count(*) from raw.{spec.name}").fetchone()[0]
    read = 0
    while rows := cur.fetchmany(batch):
        out: list[Row] = []
        for r in rows:
            r = list(r)
            for i, fn in convs:
                r[i] = fn(r[i]) if r[i] is not None else None
            out.append((source_name, *r))
        con.executemany(insert, out)
        read += len(out)
    after = con.execute(f"select count(*) from raw.{spec.name}").fetchone()[0]
    return read, after - before


def run(source: Path, source_name: str, warehouse: Path, full_refresh: bool = False) -> dict[str, tuple[int, int]]:
    if not source.exists():
        raise FileNotFoundError(f"Source database not found: {source}")
    warehouse.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(warehouse))
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    try:
        con.execute("create schema if not exists raw")
        con.execute(LOAD_LOG_DDL)
        results: dict[str, tuple[int, int]] = {}
        for spec in TABLES:
            read, inserted = load_table(con, src, spec, source_name, full_refresh)
            results[spec.name] = (read, inserted)
            con.execute("insert into raw._load_log values (?, ?, ?, ?, ?)",
                        [source_name, spec.name, datetime.now(UTC).replace(tzinfo=None), read, inserted])
        return results
    finally:
        src.close()
        con.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default="cda.db", help="SQLite file with the CDA app schema")
    ap.add_argument("--source-name", default="app", help="value for raw.*.source_system (app | synthetic)")
    ap.add_argument("--warehouse", default="warehouse/cda.duckdb")
    ap.add_argument("--full-refresh", action="store_true", help="delete this source's rows first")
    a = ap.parse_args()
    for table, (read, inserted) in run(Path(a.source), a.source_name, Path(a.warehouse), a.full_refresh).items():
        print(f"{a.source_name}.{table}: read={read} inserted={inserted}")


if __name__ == "__main__":
    main()
