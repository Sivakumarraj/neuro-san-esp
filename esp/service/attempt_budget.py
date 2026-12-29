"""Single-host operator allowance. Only the explicit init command creates state."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime
from pathlib import Path

ENV = "ESP_ATTEMPT_DB"
STOP = "ESP daily attempt budget"


class Unavailable(RuntimeError):
    def __init__(self):
        super().__init__(f"{STOP} unavailable. Check {ENV} and its initialized database.")


class Exhausted(RuntimeError):
    def __init__(self):
        super().__init__(f"{STOP} exhausted")


def _today() -> str:
    return datetime.now(UTC).date().isoformat()


def _update(*, create=False, limit=None, charge=False) -> dict:
    path = Path(os.environ.get(ENV, ""))
    if not path.is_absolute():
        raise Unavailable()
    if limit is not None and (type(limit) is not int or not 0 <= limit <= 2**63 - 1):
        raise ValueError("Expected a nonnegative integer limit")
    try:
        if create:
            # Exclusive creation prevents reinitializing a spent or damaged database.
            path.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db, db:
            writing = charge or limit is not None
            db.execute("BEGIN IMMEDIATE" if writing else "BEGIN")
            today = _today()
            if create:
                db.execute("CREATE TABLE budget(day TEXT, used INTEGER, cap INTEGER)")
                db.execute("INSERT INTO budget VALUES (?, 0, ?)", (today, limit))
            [(day, used, cap)] = db.execute("SELECT day, used, cap FROM budget").fetchall()
            if (date.fromisoformat(day).isoformat() != day or day > today
                    or type(used) is not int or used < 0 or type(cap) is not int or cap < 0):
                raise Unavailable()
            if day != today:
                used = 0
            if limit is not None:
                cap = limit
            if charge:
                if used >= cap:
                    raise Exhausted()
                used += 1
            if writing:
                db.execute("UPDATE budget SET day=?, used=?, cap=?", (today, used, cap))
            return {"day": today, "used": used, "limit": cap, "remaining": max(0, cap - used)}
    except (sqlite3.Error, OSError, TypeError, ValueError) as exc:
        raise Unavailable() from exc


def initialize(limit: int) -> dict:
    return _update(create=True, limit=limit)


def set_limit(limit: int) -> dict:
    return _update(limit=limit)


def status() -> dict:
    return _update()


def check() -> None:
    if ENV in os.environ and not status()["remaining"]:
        raise Exhausted()


def reserve() -> None:
    if ENV in os.environ:
        _update(charge=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--init", type=int, metavar="LIMIT")
    action.add_argument("--set-limit", type=int, metavar="LIMIT")
    action.add_argument("--status", action="store_true")
    args = parser.parse_args()
    try:
        if args.init is not None:
            result = initialize(args.init)
        elif args.set_limit is not None:
            result = set_limit(args.set_limit)
        else:
            result = status()
    except (Unavailable, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
