"""Check standalone verification on different Meridian corpora, without agent inference."""
from collections import Counter

from esp.autopsy import is_multi_penalty
from esp.eval.penalty_tool import Ledger, request
from esp.eval.suites import build_suites
from esp.eval.world import build_world, documents


def check_worlds(seeds: tuple[int, ...] = (8759, 8760, 8761)) -> dict:
    counts = Counter()
    failed = []
    for seed in seeds:
        world = build_world(seed)
        docs = documents(world)
        book = Ledger.from_documents(docs, manifest=set(docs))
        select, judge = build_suites(world=world)
        for task in select + judge:
            query = request(task.question)
            if query is None and not is_multi_penalty(task.question):
                continue
            counts[query.kind if query else "unrecognised"] += 1
            if (not query or not is_multi_penalty(task.question)
                    or str(book.verify(task.question).amount) != task.answer):
                failed.append([seed, task.task_id])
    return {"worlds": len(seeds), "checked": counts.total(), "kinds": dict(counts),
            "failed": failed}
