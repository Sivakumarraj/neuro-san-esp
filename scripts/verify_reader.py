"""Run a paired local retrieval experiment through the authenticated reviewer API."""

import argparse
import json
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--linked", action="store_true", help="include linked retrieval")
    args = parser.parse_args()
    modes = (1, 3, "linked") if args.linked else (1, 3)
    sys.path.insert(0, str(ROOT))
    from start_reviewer import configure

    configure()
    from fastapi.testclient import TestClient

    from apps.web import serve
    from apps.web.local_model import HASHES, REVISION
    from esp.eval.tasks import TASKS

    serve.PER_CLIENT_HOURLY = len(modes) * len(TASKS) + 1
    serve.ACCESS_TOKEN = secrets.token_urlsafe(32)
    headers = {"Authorization": "Bearer " + serve.ACCESS_TOKEN}
    rows = []
    with TestClient(serve.build_app(reviewer_keys=True)) as client:
        for task in TASKS:
            for width in modes:
                response = client.post(
                    "/api/local", headers=headers, json={"question": task.question, "width": width}
                )
                if not response.is_success:
                    print(task.task_id, width, response.text, file=sys.stderr)
                    response.raise_for_status()
                data = response.json()
                print(task.task_id, width, data["correct"], file=sys.stderr, flush=True)
                rows.append(
                    dict(
                        task_id=task.task_id,
                        question=task.question,
                        hops=task.hops,
                        width=width,
                        **data,
                    )
                )
    report = {
        "revision": REVISION,
        "sha256": HASHES,
        "protocol": "Meridian fitness tasks, paired",
        "calls": sum(r["model_calls"] for r in rows),
        "correct": {str(k): sum(r["correct"] for r in rows if r["width"] == k) for k in modes},
        "results": rows,
    }
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
