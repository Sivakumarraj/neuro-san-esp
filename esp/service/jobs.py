"""Local, single-worker measurement history. No provider calls during recovery."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path


class JobHistory:
    def __init__(self, directory: Path, keep: int):
        self.path = directory / "jobs.sqlite3"
        self.keep = keep

    def recover(self) -> dict[str, dict]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, "
                       "state TEXT NOT NULL, body TEXT NOT NULL)")
            self._prune(db)
            rows = db.execute("SELECT id, state, body FROM jobs ORDER BY rowid").fetchall()
            for key, state, body in rows:
                job = json.loads(body)
                if (not isinstance(job, dict) or job.get("id") != key
                        or job.get("state") != state or state not in {"running", "done", "error"}
                        or not isinstance(job.get("reports"), list)
                        or not isinstance(job.get("done"), int)
                        or not isinstance(job.get("total"), int)):
                    raise ValueError("Invalid measurement record")
                if state == "running":
                    job.update(state="error", current=None,
                               error="Measurement interrupted by restart. No requests retried.")
                    db.execute("UPDATE jobs SET state='error', body=? WHERE id=?",
                               (json.dumps(job), key))
            self._prune(db)
            return {key: json.loads(body) for key, body in
                    db.execute("SELECT id, body FROM jobs ORDER BY rowid")}

    def _prune(self, db: sqlite3.Connection) -> None:
        db.execute("DELETE FROM jobs WHERE rowid IN (SELECT rowid FROM jobs "
                   "WHERE state != 'running' ORDER BY rowid DESC LIMIT -1 OFFSET ?)",
                   (self.keep,))

    def save(self, job: dict) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO jobs VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE "
                       "SET state=excluded.state, body=excluded.body",
                       (job["id"], job["state"], json.dumps(job, allow_nan=False)))
            if job["state"] != "running":
                self._prune(db)
