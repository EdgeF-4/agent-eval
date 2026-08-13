"""Run-history persistence on SQLite (standard library).

History is the difference between an eval tool and a regression harness: you
cannot flag a regression without remembering what "good" looked like. Each run
is stored in full as JSON (lossless, inspectable) alongside summary columns for
fast listing, and a small ``baselines`` table records which run is the baseline
for each suite.
"""

from __future__ import annotations

import json
import os
import sqlite3

from .models import RunResult

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    rowid_seq    INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id       TEXT UNIQUE NOT NULL,
    suite_name   TEXT NOT NULL,
    suite_version TEXT,
    suite_hash   TEXT,
    adapter      TEXT,
    model        TEXT,
    seed         INTEGER,
    started_at   TEXT,
    finished_at  TEXT,
    label        TEXT,
    total        INTEGER,
    passed       INTEGER,
    failed       INTEGER,
    pass_rate    REAL,
    mean_score   REAL,
    total_cost_usd REAL,
    mean_latency_ms REAL,
    data         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS baselines (
    suite_name TEXT PRIMARY KEY,
    run_id     TEXT NOT NULL
);
"""


class Store:
    """A thin SQLite-backed run history."""

    def __init__(self, path: str = ".agenteval/history.db") -> None:
        self.path = path
        if path != ":memory:":
            parent = os.path.dirname(os.path.abspath(path))
            os.makedirs(parent, exist_ok=True)
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    # -- lifecycle --------------------------------------------------------
    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Store":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # -- writes -----------------------------------------------------------
    def save_run(self, run: RunResult) -> None:
        self._conn.execute(
            """
            INSERT OR REPLACE INTO runs (
                run_id, suite_name, suite_version, suite_hash, adapter, model,
                seed, started_at, finished_at, label, total, passed, failed,
                pass_rate, mean_score, total_cost_usd, mean_latency_ms, data
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                run.run_id,
                run.suite_name,
                run.suite_version,
                run.suite_hash,
                run.adapter,
                run.model,
                run.seed,
                run.started_at,
                run.finished_at,
                run.label,
                run.total,
                run.passed,
                run.failed,
                run.pass_rate,
                run.mean_score,
                run.total_cost_usd,
                run.mean_latency_ms,
                json.dumps(run.to_dict()),
            ),
        )
        self._conn.commit()

    def set_baseline(self, suite_name: str, run_id: str) -> None:
        if self.get_run(run_id) is None:
            raise KeyError(f"cannot set baseline: no run '{run_id}' in history")
        self._conn.execute(
            "INSERT OR REPLACE INTO baselines (suite_name, run_id) VALUES (?, ?)",
            (suite_name, run_id),
        )
        self._conn.commit()

    # -- reads ------------------------------------------------------------
    def get_run(self, run_id: str) -> RunResult | None:
        row = self._conn.execute(
            "SELECT data FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
        if row is None:
            return None
        return self._decode_run(row["data"], run_id)

    def latest_run(self, suite_name: str | None = None) -> RunResult | None:
        if suite_name is None:
            row = self._conn.execute(
                "SELECT data FROM runs ORDER BY rowid_seq DESC LIMIT 1"
            ).fetchone()
        else:
            row = self._conn.execute(
                "SELECT data FROM runs WHERE suite_name = ? ORDER BY rowid_seq DESC LIMIT 1",
                (suite_name,),
            ).fetchone()
        if row is None:
            return None
        return self._decode_run(row["data"], "latest run")

    @staticmethod
    def _decode_run(raw: str, label: str) -> RunResult:
        """Turn corrupt persisted history into one actionable store error."""
        try:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise TypeError("stored run must be a JSON object")
            return RunResult.from_dict(data)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise sqlite3.DatabaseError(
                f"stored history for {label!r} is invalid: {exc}. "
                "Move the damaged history database aside, rerun `agent-eval run`, "
                "and set a new baseline"
            ) from exc

    def list_runs(self, suite_name: str | None = None, limit: int = 50) -> list[dict]:
        query = (
            "SELECT run_id, suite_name, suite_version, adapter, model, finished_at, "
            "label, total, passed, failed, pass_rate, mean_score, total_cost_usd "
            "FROM runs"
        )
        params: tuple = ()
        if suite_name is not None:
            query += " WHERE suite_name = ?"
            params = (suite_name,)
        query += " ORDER BY rowid_seq DESC LIMIT ?"
        params = params + (limit,)
        rows = self._conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def get_baseline_id(self, suite_name: str) -> str | None:
        row = self._conn.execute(
            "SELECT run_id FROM baselines WHERE suite_name = ?", (suite_name,)
        ).fetchone()
        return row["run_id"] if row else None

    def get_baseline(self, suite_name: str) -> RunResult | None:
        run_id = self.get_baseline_id(suite_name)
        return self.get_run(run_id) if run_id else None
