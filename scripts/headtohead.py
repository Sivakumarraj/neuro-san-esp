"""The head-to-head: designer against champion, on unseen questions, capped.

    make headtohead                 # the plan and its price; nothing is spent
    make headtohead REHEARSE=1      # the whole run against a simulated provider, $0
    make headtohead GO=1            # measure for real, stopping at the cap

Models are pinned for the run (ESP_PIN_MODELS=1): an exhausted model stops it
rather than being swapped. See esp/evolve/headtohead.py for why.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from esp.config import bootstrap  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--questions", type=int,
                        help="questions from the start of the suite (default: 100 judge rows "
                             "or all rows in an explicitly selected suite)")
    parser.add_argument("--tasks", help="named suite or JSON/JSONL question file")
    parser.add_argument("--pair", choices=("legacy", "review"), default="legacy",
                        help="review uses Designer and two-agent 2cc4 on the same model")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--budget", type=float, default=4.50,
                        help="estimated dollar threshold checked before each batch")
    parser.add_argument("--out", default=None, help="directory for the log and summary")
    parser.add_argument("--chunk-size", type=int, default=4,
                        help="questions per network in each saved batch (1 to 4)")
    parser.add_argument("--max-batches", type=int,
                        help="maximum new batches in this invocation; 2 for one matched pair")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--go", action="store_true", help="spend: ask the provider")
    mode.add_argument("--rehearse", action="store_true",
                      help="run everything against a simulated provider, $0")
    args = parser.parse_args(argv)
    if not math.isfinite(args.budget) or args.budget < 0:
        parser.error("--budget must be a finite, nonnegative dollar amount")
    if args.repeats < 1:
        parser.error("--repeats must be positive")

    os.environ.setdefault("ESP_PIN_MODELS", "1")
    bootstrap()

    from esp.config import configured_provider
    from esp.eval.judge_plus import JUDGE_200
    from esp.eval.runner import run_settings
    from esp.evolve import headtohead as h2h
    from esp.measure import SuiteError, load_suite

    try:
        suite, tasks = load_suite(args.tasks) if args.tasks else ("meridian-judge-200", JUDGE_200)
    except (OSError, SuiteError) as exc:
        parser.error(str(exc))
    count = args.questions if args.questions is not None else (
        len(tasks) if args.tasks else 100)
    if not 0 < count <= len(tasks):
        parser.error(f"--questions takes 1 to {len(tasks)}")
    if (args.tasks or args.pair != "legacy") and args.go and not args.out:
        parser.error("--tasks or --pair review with --go requires an explicit --out directory")
    if not 1 <= args.chunk_size <= h2h.CHUNK:
        parser.error(f"--chunk-size takes 1 to {h2h.CHUNK}")
    if args.max_batches is not None and args.max_batches < 1:
        parser.error("--max-batches must be positive")
    provider = configured_provider()
    contenders = h2h.review_pair() if args.pair == "review" else h2h.contenders()
    plan = h2h.Plan(tasks[:count], args.repeats, args.budget,
                    contenders, chunk_size=args.chunk_size)
    print(f"provider: {provider}")
    print(plan.describe())
    if not (args.go or args.rehearse):
        print("\nplan only: nothing spent. GO=1 measures, REHEARSE=1 simulates.")
        return 0

    if args.rehearse:
        out = Path(args.out or tempfile.mkdtemp(prefix="headtohead-rehearsal-"))
        measure = h2h.rehearsal_measure
    else:
        out = Path(args.out or ROOT / "results" / "headtohead" / provider)
        measure = h2h.live_measure
    out.mkdir(parents=True, exist_ok=True)
    log = h2h.Log(out / "runs.jsonl")
    print(f"\nlog: {log.path} ({len(log.rows)} chunk(s) already measured)")
    if any(bool(row.get("rehearsal")) != args.rehearse for row in log.rows):
        print("stopping: live and rehearsal results need separate --out directories",
              file=sys.stderr)
        return 1
    if clash := log.clash(plan):
        print(f"stopping: {clash}", file=sys.stderr)
        return 1
    manifest = out / "run-manifest.json"
    identity = {
        "schema": 1,
        "suite": suite,
        "task_count": len(plan.tasks),
        "tasks_sha256": hashlib.sha256(
            json.dumps([asdict(task) for task in plan.tasks], sort_keys=True).encode()
        ).hexdigest(),
        "repeats": plan.repeats,
        "chunk_size": plan.chunk_size,
        "provider": provider,
        "rehearsal": args.rehearse,
        "networks": {contender.label: contender.genome_hash for contender in plan.field_},
        "settings": run_settings(),
    }
    if manifest.exists():
        try:
            saved = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = None
        if saved != identity:
            print("stopping: the run manifest differs; use a new --out directory",
                  file=sys.stderr)
            return 1
    elif (args.tasks or args.pair != "legacy") and log.rows:
        print("stopping: existing log has no manifest for this suite; use a new --out",
              file=sys.stderr)
        return 1
    elif not log.rows:
        with manifest.open("x", encoding="utf-8") as out_file:
            json.dump(identity, out_file, indent=2)
            out_file.write("\n")
    stopped = h2h.run(plan, measure, log, max_batches=args.max_batches)
    summary = h2h.summarise(log, plan)
    summary["provider"] = provider
    summary["suite"] = suite
    summary["stopped"] = stopped
    summary["rehearsal"] = bool(args.rehearse)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n",
                                      encoding="utf-8")
    print(f"\nstopped: {stopped}")
    print(h2h.render(summary))
    if args.rehearse:
        print("\nrehearsal: simulated answers, not a measurement.")
    # Unfinished is not success: a script or `make` reading the exit code must
    # not take a run the cap or the provider stopped for a complete one.
    return 0 if stopped == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
