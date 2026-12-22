"""Run matched Gemini trials on a billing-disabled project. Default is offline."""

import argparse
import hashlib
import json
import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "gemini-3.5-flash-lite"


def can_attempt(previous_limits, retries):
    return previous_limits <= retries


def validate_network(row, spec):
    if row.get("genome_hash") != spec["network_hash"]:
        raise ValueError("Worker genome differs from the requested network")


def checkpoint_path(folder, spec):
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    return folder / f"{spec['task_id']}-{spec['network']}-{digest[:16]}.json"


# Read the December archive without treating it as current live measurements.
FROZEN_V2_GRADER = "b92689d59e79df98e49653d9309c5ebb2e4efa27084d43f6140e0972be7fb7a5"


def resolve_checkpoint(folder, spec, live):
    path = checkpoint_path(folder, spec)
    if not path.exists() and spec.get("grader_hash") not in (None, FROZEN_V2_GRADER):
        archived = dict(spec, grader_hash=FROZEN_V2_GRADER)
        old = checkpoint_path(folder, archived)
        if old.exists():
            if live:
                sys.exit("Frozen v2 archive is read-only. Use offline status or the new pilot.")
            return old, archived
    return path, spec


def legacy_complete(folder, spec):
    path = checkpoint_path(folder, spec)
    if not path.exists():
        return False
    row = json.loads(path.read_text("utf8"))
    if any(row.get(k) != v for k, v in spec.items()):
        raise ValueError("Legacy checkpoint mismatch")
    return True


def original_spec(suite, task, network):
    return dict(suite=suite, task_id=task.task_id, question=task.question,
                expected=task.answer, network=network, model=MODEL, width=10,
                protocol="reviewer-v1")


def gap_plan(folder, suites, expected=None):
    gaps = {(task.task_id, network)
            for suite, tasks in suites for task in tasks
            for network in ("designer", "2cc4")
            if not legacy_complete(folder, original_spec(suite, task, network))}
    if expected is not None and len(gaps) != expected:
        sys.exit(f"Expected {expected} original gaps, found {len(gaps)}. Check v1 archive.")
    return gaps


def identity(network):
    from esp.eval.world import build_world, documents
    from esp.evolve import paid
    from esp.serving import conversational, retarget

    source = paid.judged_designer() if network == "designer" else paid.winner()
    genome = conversational(retarget(source, MODEL, MODEL))
    corpus = json.dumps(documents(build_world()), sort_keys=True).encode()
    return {
        "network_hash": genome.genome_hash(),
        "corpus_hash": hashlib.sha256(corpus).hexdigest(),
        "grader_hash": hashlib.sha256((ROOT / "esp/eval/tasks.py").read_bytes()).hexdigest(),
    }


def summarize(suite, tasks, rows):
    """Compare matched trials only, including explicit missing task IDs."""
    by_key = {(r["task_id"], r["network"]): r for r in rows}
    names = ("designer", "2cc4")
    paired = [t.task_id for t in tasks if all((t.task_id, n) in by_key for n in names)]
    result = {"suite": suite, "pairs": len(paired), "planned": len(tasks)}
    for n, other in (names, names[::-1]):
        group = [by_key[t, n] for t in paired]
        result[n] = {
            k: round(sum(r[k] for r in group), 3)
            for k in ("correct", "tokens", "model_calls", "seconds")
        }
        result[n]["missing"] = [t.task_id for t in tasks if (t.task_id, n) not in by_key]
        result[n]["unique_wins"] = sum(
            by_key[t, n]["correct"] and not by_key[t, other]["correct"]
            for t in paired
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--free-tier-confirmed", action="store_true")
    parser.add_argument("--retry-limits", type=int, choices=(0, 1, 2), default=0,
                        help="Lifetime extra attempts per v2 time/step limit, one per invocation")
    parser.add_argument("--legacy", action="store_true", help="Read v1 results offline only")
    parser.add_argument("--only-missing-v1", action="store_true",
                        help="Skip tasks already saved in v1 without pooling results")
    parser.add_argument("--expect-gaps", type=int, help="Verify v1 gap count before calling Gemini")
    parser.add_argument("--prompt-key", action="store_true", help="Read key without saving it")
    args = parser.parse_args()
    if args.expect_gaps is not None and not args.only_missing_v1:
        parser.error("--expect-gaps requires --only-missing-v1")
    if args.prompt_key and not args.free_tier_confirmed:
        parser.error("--prompt-key requires --free-tier-confirmed")
    if args.only_missing_v1 and (args.legacy or not (ROOT / "runs/gemini-final").is_dir()):
        parser.error("Missing-only mode requires local v1 checkpoints and v2 output")
    if args.legacy and args.free_tier_confirmed:
        parser.error("Legacy checkpoints are read-only")
    if args.free_tier_confirmed:
        for path in (ROOT / "runs/gemini-v2").glob("*.json"):
            if json.loads(path.read_text("utf8")).get("grader_hash") == FROZEN_V2_GRADER:
                sys.exit("Frozen v2 archive is read-only. Use offline status or the new pilot.")
    logging.disable(logging.CRITICAL)
    sys.path.insert(0, str(ROOT))
    os.environ["ESP_NO_DOTENV"] = "1"

    from apps.web import byok
    from esp.config import key_problem, load_env
    from esp.eval.fresh import FRESH
    from esp.eval.tasks import TASKS, grade

    if byok.PROVIDERS["gemini"][1] != MODEL:
        sys.exit("Model changed. Review configuration.")
    suites = (("fitness", TASKS), ("fresh", FRESH))
    gaps = (gap_plan(ROOT / "runs/gemini-final", suites, args.expect_gaps)
            if args.only_missing_v1 else None)
    pending = set(gaps or ())
    key = ""
    if args.free_tier_confirmed:
        os.environ.pop("GOOGLE_API_KEY", None)
        if args.prompt_key:
            from getpass import getpass
            key = getpass("Gemini free-tier key: ").strip()
        else:
            load_env(ROOT / ".env")
            key = os.environ.pop("GOOGLE_API_KEY", "")
        if key_problem(key, "GOOGLE_API_KEY") or byok.mismatched_key("gemini", key):
            sys.exit("Invalid local Gemini key configuration.")
    folder = ROOT / ("runs/gemini-final" if args.legacy else "runs/gemini-v2")
    identities = {} if args.legacy else {n: identity(n) for n in ("designer", "2cc4")}
    interrupted = False
    stopped = folder / "stops.log"
    limited = {}
    if stopped.exists():
        for line in stopped.read_text("utf8").splitlines():
            parts = line.split()
            if len(parts) >= 3 and parts[-1] in ("time_limit", "step_limit", "timeout"):
                limited[parts[-2]] = limited.get(parts[-2], 0) + 1
    for suite, tasks in suites:
        rows = []
        for index, task in enumerate(tasks):
            for network in ("designer", "2cc4") if index % 2 == 0 else ("2cc4", "designer"):
                spec = original_spec(suite, task, network)
                if gaps is not None and (task.task_id, network) not in gaps:
                    continue
                if not args.legacy:
                    spec.update(identities[network], protocol="reviewer-v2",
                                accepted=list(task.accepted or (task.answer,)))
                path, spec = resolve_checkpoint(folder, spec, bool(key))
                digest = path.stem.rsplit("-", 1)[1]
                if path.exists():
                    row = json.loads(path.read_text("utf8"))
                    if any(row[k] != v for k, v in spec.items()):
                        sys.exit("Checkpoint mismatch")
                    if not args.legacy:
                        validate_network(row, spec)
                    if not args.legacy and row["correct"] != grade(task, row["answer"]):
                        sys.exit("Checkpoint grade mismatch")
                elif key:
                    if not can_attempt(limited.get(digest, 0), args.retry_limits):
                        continue
                    folder.mkdir(parents=True, exist_ok=True)
                    print("Running", task.task_id, network, flush=True)
                    data = byok.ask("gemini", key, network, task.question)
                    status = data.get("status")
                    if status:
                        reason = (
                            status if status in ("quota", "timeout", "provider_error") else "error"
                        )
                        if data.get("reason") in (
                            "rate_limit", "step_limit", "time_limit", "agent_exception",
                            "invalid_usage_or_answer",
                        ):
                            reason = data["reason"]
                        with (folder / "stops.log").open("a", encoding="utf8") as stream:
                            print(datetime.now(UTC), task.task_id, network, digest, reason,
                                  file=stream)
                        if reason in ("time_limit", "step_limit", "timeout") and not interrupted:
                            interrupted = True
                            print("Incomplete", task.task_id, network, reason, flush=True)
                            continue
                        sys.exit("Stopped: " + reason)
                    validate_network(data, spec)
                    interrupted = False
                    row = {**spec, **data, "utc": datetime.now(UTC).isoformat()}
                    row["expected"] = task.answer
                    row["correct"] = grade(task, data["answer"])
                    raw = json.dumps(row, indent=2)
                    if key in raw or row["model"] != MODEL or row["provider"] != "gemini":
                        sys.exit("Unexpected worker response")
                    tmp = path.with_suffix(".tmp")
                    tmp.write_text(raw, encoding="utf8")
                    tmp.replace(path)
                    print(
                        "Saved",
                        task.task_id,
                        network,
                        row["correct"],
                        row["model_calls"],
                        flush=True,
                    )
                else:
                    continue
                rows.append(row)
                pending.discard((task.task_id, network))
        if gaps is None:
            print(json.dumps(summarize(suite, tasks, rows)))
    if gaps is not None:
        print(json.dumps({"original_gaps": len(gaps), "completed_v2": len(gaps) - len(pending),
                          "remaining": len(pending), "pending": sorted(pending)}))


if __name__ == "__main__":
    main()
