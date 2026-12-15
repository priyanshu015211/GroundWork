"""Small, transaction-safe SQLite repository for a single application process."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class RunStore:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = threading.RLock()
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(
                """CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    data TEXT NOT NULL
                )"""
            )
            db.execute("CREATE INDEX IF NOT EXISTS runs_owner_date ON runs(owner, created_at DESC)")

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        return connection

    def create(self, owner: str, run: dict) -> None:
        with self._lock, self._connect() as db:
            db.execute(
                "INSERT INTO runs(id, owner, status, created_at, data) VALUES (?, ?, ?, ?, ?)",
                (run["id"], owner, run["status"], run["created_at"], json.dumps(run)),
            )

    def get(self, run_id: str, owner: str | None = None) -> dict | None:
        query = "SELECT data FROM runs WHERE id = ?"
        args = [run_id]
        if owner is not None:
            query += " AND owner = ?"
            args.append(owner)
        with self._connect() as db:
            row = db.execute(query, args).fetchone()
        return json.loads(row["data"]) if row else None

    def update(self, run_id: str, change: Callable[[dict], None]) -> dict | None:
        with self._lock, self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT data FROM runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                return None
            run = json.loads(row["data"])
            change(run)
            run["updated_at"] = utcnow()
            db.execute(
                "UPDATE runs SET status = ?, data = ? WHERE id = ?",
                (run["status"], json.dumps(run), run_id),
            )
        return run

    def list(self, owner: str, limit: int = 50) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT data FROM runs WHERE owner = ? ORDER BY created_at DESC LIMIT ?",
                (owner, limit),
            ).fetchall()
        keys = (
            "id", "topic", "mode", "provider", "status", "stage", "progress",
            "created_at", "updated_at", "finished_at", "metrics", "example_id",
        )
        return [{key: run.get(key) for key in keys} for run in (json.loads(r["data"]) for r in rows)]

    def count(self, *, owner: str | None = None, active_only: bool = False) -> int:
        conditions, args = [], []
        if owner is not None:
            conditions.append("owner = ?")
            args.append(owner)
        if active_only:
            conditions.append("status IN ('queued', 'running')")
        query = "SELECT COUNT(*) FROM runs"
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        with self._connect() as db:
            return db.execute(query, args).fetchone()[0]

    def delete(self, run_id: str, owner: str) -> bool:
        with self._lock, self._connect() as db:
            result = db.execute(
                "DELETE FROM runs WHERE id = ? AND owner = ? AND status NOT IN ('queued', 'running')",
                (run_id, owner),
            )
        return result.rowcount > 0

    def recover_interrupted(self) -> int:
        with self._connect() as db:
            ids = [r["id"] for r in db.execute("SELECT id FROM runs WHERE status IN ('queued', 'running')")]
        for run_id in ids:
            def interrupt(run: dict) -> None:
                run["status"] = "failed"
                run["finished_at"] = utcnow()
                run["error"] = "The server restarted before this run finished. Start a new research run."
                run["events"].append({
                    "id": run["events"][-1]["id"] + 1 if run["events"] else 1, "at": utcnow(), "stage": run["stage"],
                    "message": run["error"], "kind": "warning",
                })
            self.update(run_id, interrupt)
        return len(ids)


    def recover_interrupted_challenges(self) -> int:
        """Mark abandoned paid reviews as failed without restarting them on boot."""
        with self._connect() as db:
            rows = db.execute("SELECT id, data FROM runs").fetchall()
        ids = []
        for row in rows:
            review = json.loads(row["data"]).get("claim_challenge") or {}
            if review.get("status") in {"queued", "running"}:
                ids.append(row["id"])
        for run_id in ids:
            def recover(item: dict) -> None:
                review = item.get("claim_challenge") or {}
                if review.get("status") in {"queued", "running"}:
                    review["status"] = "failed"
                    review["finished_at"] = utcnow()
                    review["error"] = "The server restarted during the challenge. No automatic retry was made."
            self.update(run_id, recover)
        return len(ids)
