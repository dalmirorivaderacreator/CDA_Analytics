"""Pipeline tests: generator determinism and loader idempotency/incrementality."""
import sqlite3
from datetime import date

import duckdb

from pipelines import extract_load
from pipelines.generate_synthetic import Simulator

END = date(2026, 11, 30)


def _generate(path, seed=7, cases=120, days=30):
    sim = Simulator(seed=seed, days=days, n_cases=cases, end_date=END)
    sim.run()
    return sim.write(path)


def _count(db, table):
    con = sqlite3.connect(db)
    try:
        return con.execute(f"select count(*) from {table}").fetchone()[0]
    finally:
        con.close()


def test_generator_is_deterministic(tmp_path):
    a = _generate(tmp_path / "a.db")
    b = _generate(tmp_path / "b.db")
    assert a == b and a["cases"] > 0
    c = _generate(tmp_path / "c.db", seed=8)
    assert c != a


def test_loader_is_idempotent_and_incremental(tmp_path):
    src, wh = tmp_path / "src.db", tmp_path / "wh.duckdb"
    _generate(src)

    first = extract_load.run(src, "synthetic", wh)
    assert first["cases"][1] == _count(src, "cases")

    again = extract_load.run(src, "synthetic", wh)
    assert all(inserted == 0 for _, inserted in again.values())

    con = duckdb.connect(str(wh))
    try:
        n = con.execute("select count(*) from raw.cases").fetchone()[0]
        assert n == _count(src, "cases")
        sources = {r[0] for r in con.execute("select distinct source_system from raw.cases").fetchall()}
        assert sources == {"synthetic"}
    finally:
        con.close()


def test_two_sources_coexist(tmp_path):
    s1, s2, wh = tmp_path / "s1.db", tmp_path / "s2.db", tmp_path / "wh.duckdb"
    _generate(s1, seed=1)
    _generate(s2, seed=2)
    extract_load.run(s1, "app", wh)
    extract_load.run(s2, "synthetic", wh)
    con = duckdb.connect(str(wh))
    try:
        rows = dict(con.execute("select source_system, count(*) from raw.cases group by 1").fetchall())
        assert set(rows) == {"app", "synthetic"}
    finally:
        con.close()
