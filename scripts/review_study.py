"""Local Qwen study with a fixed attempt allowance and resumable result ledger.

Run as python -m scripts.review_study from a checkout. No paid fallback.
"""
import argparse
import hashlib
import json
import random
from pathlib import Path

from apps.web import byok
from apps.web.qwen_chat import DIGEST
from esp.eval import runner
from esp.eval.fresh import FRESH
from esp.eval.tasks import grade
from esp.service.file_lock import FileLock


def resume(path, plan):
    if not path.exists():
        return {"plan": plan, "rows": {}, "complete": False}
    state = json.loads(path.read_text(encoding="utf-8"))
    if state["plan"] != plan:
        raise ValueError("Different study plan. Choose a new output path.")
    return state


def evaluate(path, pool, tasks, limit):
    plan = {"model_sha256": DIGEST, "protocol": 1, "attempt_limit": limit,
            "arms": {name: pair[0] for name, pair in pool.items()},
            "tasks": [t.task_id for t in tasks], "inputs": runner._input_digest(tasks)}
    state = resume(path, plan)
    rows = state["rows"]

    def save():
        runner._write_atomically(path, json.dumps(state, indent=2, sort_keys=True) + "\n")

    for task in tasks:
        for name, snapshot in pool.values():
            key = f"{task.task_id}/{name}"
            if key in rows:
                continue
            # A killed worker may have spent its entire allowance. Never replay silently.
            rows[key] = {"status": "interrupted"}
            save()
            result = byok.ask("qwen", "", name, task.question, snapshot=snapshot, limit=limit)
            if "status" not in result:
                if (result["network"] != name or result["attempts"] > limit
                        or (snapshot and result["source_hash"] != name)
                        or hashlib.sha256(result["hocon"].encode()).hexdigest()
                        != result["hocon_sha256"]):
                    raise ValueError("Inconsistent model run")
                result.update(status="measured", correct=grade(task, result["answer"]),
                              expected=task.answer)
            rows[key] = dict(result, question=task.question)
            save()
            print(key, result["status"], result.get("correct"), flush=True)
    state["complete"] = all(r["status"] == "measured" for r in rows.values())
    save()
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--questions", type=int, choices=range(1, len(FRESH) + 1), default=1)
    parser.add_argument("--limit", type=int, choices=range(1, 13), default=6)
    args = parser.parse_args()
    if not byok.qwen_available():
        parser.error("Install the qwen extra and set ESP_QWEN_FILE")
    data = byok.search(top=200)
    if not data["ranked"] or not data["examples"]:
        parser.error("No ranked population")
    leader = data["examples"][0]
    control = random.Random(data["seed"]).choice(data["examples"])
    pool = {"first_ranked": (leader["genome"], leader["snapshot"]),
            "parent": (leader["parent"], leader["baseline"]),
            "uniform_random": (control["genome"], control["snapshot"]),
            "designer": ("designer", None)}
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with FileLock(args.out.with_suffix(".lock")):
        state = evaluate(args.out, pool, FRESH[:args.questions], args.limit)
    return 0 if state["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
