"""Replay the reviewed Gemini archive offline. Never writes to runs/."""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from esp.eval.fresh import FRESH  # noqa: E402
from esp.eval.tasks import BENCHMARK_PROTOCOL, TASKS, benchmark_grade, grade  # noqa: E402

ARCHIVE = "7b3b52a3960db9adb14816565c5e7d239f0472cf38780eb03f011d35a2b47b44"
NETWORKS = ("designer", "2cc4")
SUITES = {"fitness": TASKS, "fresh": FRESH}

# These annotations belong exclusively to the content-checked historical replies.
# They must never be used to grade another run.
CONFLICTS = {
    ("F04", "designer"): "Opens with 143375 then revises the difference to 21625.",
    ("F12", "2cc4"): "Opens with 4 then gives a gap of 9 years.",
    ("F37", "designer"): "Opens with 369875 and tries multiple totals before 292500.",
    ("F39", "designer"): "Opens with 53500 then explicitly revises to 57625.",
    ("F40", "designer"): "Opens with 129125 then computes 154750.",
}
NOTES = {
    ("T08", "designer"): "Names tied winner C-2100 but says one occurrence instead of two.",
    ("F16", "2cc4"): "Right goods, but the contract supplies them, not the incident.",
    ("F17", "2cc4"): "Right manager via invented C-8812. The actual contract is C-2105.",
    ("F24", "2cc4"): "Right city, but switches from D19 to D10 in the explanation.",
    ("F34", "designer"): "Right count, but incorrectly claims no incidents on the contracts.",
}
WORK = {
    "T14": "12 x 375", "T15": "17 x 4500", "T16": "12 + 19",
    "F04": "165000 - 143375", "F05": "12 + 12", "F06": "4 + 12 + 16",
    "F07": "1 + 1", "F11": "165000 - 3750", "F12": "2015 - 2006",
    "F13": "16 + 12 + 12", "F14": "17 + 26 + 8 + 30", "F18": "25500 + 52500",
    "F19": "12 + 4", "F20": "12 + 8 + 12", "F25": "33000 + 5750",
    "F26": "12 + 6", "F27": "4 + 12 + 12", "F28": "1 + 1 + 1", "F29": "2 + 2",
    "F30": "9 + 25 + 35 + 33", "F31": "2 + 2", "F32": "1 + 1",
    "F33": "1039000 + 3976000 + 1960000", "F34": "three listed contracts",
    "F35": "1 + 1", "F36": "1669000 + 2657000", "F38": "11 + 14 + 28",
}


def review(key, answer, legacy, first):
    if key in CONFLICTS:
        return "ambiguous", CONFLICTS[key]
    if key == ("T08", "2cc4"):
        return "evidence_only", "Names no winner. Accepted IDs occur only in a partial list."
    if key == ("F28", "designer"):
        return "spelled_out", "Three is explicit and the calculation gives 2 + 1 = 3."
    if first and not legacy:
        return "explained", f"Opening agrees with working ({WORK[key[0]]} = {answer})."
    if first:
        return "match", f"Opening states the keyed answer {answer}."
    return "wrong", f"Reply gives a different answer from {answer}."


def audit(root=ROOT):
    rows = []
    digest = hashlib.sha256()
    remaining = {(t.task_id, n): (suite, t) for suite, tasks in SUITES.items()
                 for t in tasks for n in NETWORKS}
    for folder in ("gemini-final", "gemini-v2"):
        for path in sorted((root / "runs" / folder).glob("*.json")):
            if path.name == "report.json":
                continue
            raw = json.loads(path.read_text(encoding="utf8"))
            digest.update(json.dumps(raw, sort_keys=True).encode())
            key = raw["task_id"], raw["network"]
            if key not in remaining:
                raise ValueError("Duplicate or unknown checkpoint")
            suite, task = remaining.pop(key)
            reply = raw["answer"]
            legacy = grade(task, reply)
            if (legacy is not raw["correct"] or raw["expected"] != task.answer
                    or raw["question"] != task.question or raw["suite"] != suite):
                raise ValueError(f"Historical verdict or task changed for {key}")
            first = grade(task, reply.strip().splitlines()[0])
            verdict, reason = review(key, task.answer, legacy, first)
            rows.append(dict(source=folder, suite=suite, task_id=key[0], network=key[1],
                             legacy=legacy, first_line=first,
                             reviewed=verdict in {"match", "explained", "spelled_out"},
                             strict=benchmark_grade(task, reply), verdict=verdict,
                             reason=reason, caveat=NOTES.get(key)))
    if remaining or digest.hexdigest() != ARCHIVE:
        raise ValueError("Missing or changed archive. Annotations require the reviewed snapshot.")
    return dict(archive_sha256=ARCHIVE, strict_protocol=BENCHMARK_PROTOCOL,
                splits=summarize(rows), rows=rows)


def summarize(rows):
    groups = []
    for suite in SUITES:
        for network in NETWORKS:
            group = [r for r in rows if r["suite"] == suite and r["network"] == network]
            counts = {k: sum(r[k] for r in group)
                      for k in ("legacy", "first_line", "reviewed", "strict")}
            groups.append(dict(suite=suite, network=network, total=len(group),
                               ambiguous=sum(r["verdict"] == "ambiguous" for r in group),
                               **counts))
    return groups


if __name__ == "__main__":
    ledger = audit()
    (ROOT / "docs/answer-audit.json").write_text(json.dumps(ledger, indent=2) + "\n",
                                                 encoding="utf8", newline="\n")
    print(json.dumps(ledger["splits"], indent=2))
