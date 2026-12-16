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
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    sys.path.insert(0, str(ROOT))
    os.environ["ESP_NO_DOTENV"] = "1"

    from apps.web import byok
    from esp.config import key_problem, load_env
    from esp.eval.fresh import FRESH
    from esp.eval.tasks import TASKS, grade

    if byok.PROVIDERS["gemini"][1] != MODEL:
        sys.exit("Model changed. Review configuration.")
    key = ""
    if args.free_tier_confirmed:
        os.environ.pop("GOOGLE_API_KEY", None)
        load_env(ROOT / ".env")
        key = os.environ.pop("GOOGLE_API_KEY", "")
        if key_problem(key, "GOOGLE_API_KEY") or byok.mismatched_key("gemini", key):
            sys.exit("Invalid local Gemini key configuration.")
    folder = ROOT / "runs/gemini-final"
    interrupted = False
    stopped = folder / "stops.log"
    limited = set()
    if stopped.exists():
        for line in stopped.read_text("utf8").splitlines():
            parts = line.split()
            if len(parts) >= 3 and parts[-1] in ("time_limit", "step_limit"):
                limited.add(tuple(parts[-3:-1]))
    for suite, tasks in (("fitness", TASKS), ("fresh", FRESH)):
        rows = []
        for index, task in enumerate(tasks):
            for network in ("designer", "2cc4") if index % 2 == 0 else ("2cc4", "designer"):
                spec = dict(
                    suite=suite,
                    task_id=task.task_id,
                    question=task.question,
                    expected=task.answer,
                    network=network,
                    model=MODEL,
                    width=10,
                    protocol="reviewer-v1",
                )
                digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
                path = folder / f"{task.task_id}-{network}-{digest[:16]}.json"
                if path.exists():
                    row = json.loads(path.read_text("utf8"))
                    if any(row[k] != v for k, v in spec.items()):
                        sys.exit("Checkpoint mismatch")
                elif key:
                    if (task.task_id, network) in limited:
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
                            print(datetime.now(UTC), task.task_id, network, reason, file=stream)
                        if reason in ("time_limit", "step_limit") and not interrupted:
                            interrupted = True
                            print("Incomplete", task.task_id, network, reason, flush=True)
                            continue
                        sys.exit("Stopped: " + reason)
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
        print(json.dumps(summarize(suite, tasks, rows)))


if __name__ == "__main__":
    main()
