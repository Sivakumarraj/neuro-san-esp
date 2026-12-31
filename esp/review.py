"""Reproducible offline allocation study and local review CLI."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import time
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

from esp.lab import SIZES, case, execute, grade, optimum, tasks
from esp.study import compare, network, space, summarize

ROOT = Path(__file__).resolve().parent
SCHEMA = "esp.allocation.v1"


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def source():
    return digest(
        [
            p.read_text("utf8")
            for p in [
                ROOT / "lab.py",
                ROOT / "study.py",
                ROOT / "genome/definition.py",
                ROOT / "genome/mutations.py",
            ]
        ]
    )


def save(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(f".{uuid4().hex}.tmp")
    temp.write_text(json.dumps(obj, allow_nan=False), "utf8")
    os.replace(temp, path)


def resume(path: Path, seed: int, steps: int) -> dict:
    saved = json.loads(path.read_text("utf8"))
    data = saved.get("data", {})
    if (
        saved.get("schema") != SCHEMA
        or saved.get("source") != source()
        or saved.get("digest") != digest(data)
        or data.get("seed") != seed
        or data.get("steps") != steps
        or "test" not in data
    ):
        raise ValueError("Corrupt or incompatible checkpoint. Use a fresh output directory.")
    return saved


def inspect_network(key: str, job: int, fail: int | None, retries: int) -> dict:
    if not isinstance(key, str) or key not in space():
        raise ValueError("Choose a connected tree with five parent digits")
    if type(job) is not int or not 0 <= job <= 10**9:
        raise ValueError("Invalid case number")
    if fail is not None and type(fail) is not int:
        raise ValueError("Invalid worker")
    if type(retries) is not int:
        raise ValueError("Invalid retry budget")
    data = case(job)
    start = time.perf_counter_ns()
    run = execute(tuple(map(int, key)), data, fail, retries)
    elapsed = time.perf_counter_ns() - start
    return dict(
        **run,
        mode="deterministic",
        case=job,
        items=data[1],
        capacity=data[0],
        correct=grade(data, run),
        target=optimum(data),
        tree=key,
        elapsed_ns=elapsed,
        genome=network(key).canonical(),
    )


def check_output(folder: Path, **identity):
    """Do not replace another experiment's evidence, even on a disjoint seed range."""
    path = folder / "summary.json"
    if path.exists():
        existing = json.loads(path.read_text("utf8"))
        if not isinstance(existing, dict) or any(existing.get(k) != v for k, v in identity.items()):
            raise ValueError("Incompatible summary. Use a fresh output directory.")


def batch(folder: Path, seeds, steps: int, cancel=lambda: False):
    check_output(folder, schema=SCHEMA, source=source(), steps=steps)
    seeds = list(seeds)
    if not seeds or len(seeds) > 64 or len(set(seeds)) != len(seeds):
        raise ValueError("Expected 1-64 unique seeds")
    if not all(type(s) is int and 0 <= s <= 1000000 for s in seeds):
        raise ValueError("Invalid seed")
    try:
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL, text=True, timeout=3
        ).strip()
    except (OSError, subprocess.SubprocessError):
        revision = None
    records = []
    for seed in seeds:
        if cancel():
            raise InterruptedError
        path = folder / f"{seed}.json"
        if path.exists():
            record = resume(path, seed, steps)
        else:
            start = time.perf_counter()
            data = compare(seed, steps, final=True, cancel=cancel)
            jobs = {
                part: [dict(job=j, target=optimum(j)) for j in tasks(seed, part)] for part in SIZES
            }
            data["jobs"] = jobs
            record = dict(
                schema=SCHEMA,
                source=source(),
                digest=digest(data),
                data=data,
                timestamp=datetime.now(UTC).isoformat(),
                commit=revision,
                seconds=time.perf_counter() - start,
                python=platform.python_version(),
                platform=platform.system(),
                cpu=platform.machine(),
                mode="deterministic",
                provider="local rules",
                model=None,
                model_calls=0,
            )
            save(path, record)
        records.append(record)
    result = dict(
        schema=SCHEMA,
        source=source(),
        seeds=seeds,
        steps=steps,
        digest=digest([r["digest"] for r in records]),
        summary=summarize([r["data"] for r in records]),
        seconds=sum(r["seconds"] for r in records),
    )
    save(folder / "summary.json", result)
    return result


def export_tree(key: str) -> str:
    try:
        return network(key).to_hocon()
    except ModuleNotFoundError as error:
        if error.name != "neuro_san":
            raise
        raise ValueError(
            "HOCON export and import require Neuro-SAN. See docs/research/REPRODUCTION_GUIDE.md"
        ) from error


@lru_cache(maxsize=1)
def _export_index():
    # Index trusted exports only. Never resolve includes, substitutions or tool classes.
    exports = {export_tree(k).rstrip("\r\n"): k for k in space()}
    if len(exports) != len(space()):
        raise ValueError("Ambiguous allocation network exports")
    return exports


def import_tree(text: str) -> str:
    if len(text.encode("utf8")) <= 65536:
        key = _export_index().get(text.removeprefix("\ufeff").replace("\r\n", "\n").rstrip("\n"))
        if key is not None:
            return key
    raise ValueError("Expected an unchanged allocation export under the same model settings")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    bench = sub.add_parser("benchmark")
    bench.add_argument("--out", type=Path, default=Path("runs/allocation"))
    bench.add_argument("--seed", type=int, default=601)
    bench.add_argument("--count", type=int, default=12)
    bench.add_argument("--steps", type=int, default=8)
    restore = sub.add_parser("import", help="Recognize an unedited ESP allocation HOCON export")
    restore.add_argument("path", type=Path)
    for cmd in ("run", "validate", "export"):
        p = sub.add_parser(cmd)
        p.add_argument("key", choices=None, help="Five digits, e.g. 11111")
        p.add_argument("--case", type=int, default=601100)
    serve = sub.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--fallback-port", action="store_true", help="Use a free port if busy")
    serve.add_argument("--out", type=Path, default=Path("runs/allocation"))
    args = ap.parse_args(argv)
    if args.cmd == "serve":
        from esp.review_web import serve

        serve(args.out, args.port, args.fallback_port)
        return
    if args.cmd == "import":
        try:
            with args.path.open("rb") as stream:
                key = import_tree(stream.read(65537).decode("utf8"))
        except (OSError, ValueError) as error:
            ap.error(str(error))
        result = dict(key=key, genome=network(key).canonical())
    elif args.cmd == "benchmark":
        if not 1 <= args.count <= 64:
            ap.error("Choose 1-64 seeds")
        result = batch(args.out, range(args.seed, args.seed + args.count), args.steps)
    else:
        if args.key not in space():
            ap.error("Invalid network")
        if args.cmd == "export":
            try:
                print(export_tree(args.key))
            except ValueError as error:
                ap.error(str(error))
            return
        result = (
            network(args.key).canonical()
            if args.cmd == "validate"
            else inspect_network(args.key, args.case, None, 0)
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
