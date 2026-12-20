"""Budgeted selection among existing measured genomes. No provider or synthetic scores."""
import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from random import Random
from statistics import mean

from esp.eval import accounting
from esp.eval.measurements import FIXTURE_CACHE
from esp.eval.tasks import TASKS
from esp.genome.definition import Genome
from esp.surrogate.predictor import features

START = "459ac1a66d925b0c"  # committed designer, independent of configured provider
RESERVE = 240_000  # fixed upper bound per entire archived 17-question evaluation
ARMS = ("failure", "uniform", "random")


@dataclass(frozen=True)
class Selection:
    path: tuple[str, ...]
    winner: str


def choose(vectors: dict[str, tuple[float, ...]], start: str,
           observe: Callable[[str], tuple[bool, ...]], *, slots: int, seed: int,
           strategy: str) -> Selection:
    """The observer returns training outcomes only. Strict improvement with no losses.

    All arms share the same starting network, random probe and tie-breaking order.
    Score unseen candidates by distance-weighted interpolation on measured parents.
    Failure feedback doubles the weight of tasks missed by the current parent.
    """
    if not 1 <= slots <= len(vectors) or start not in vectors or strategy not in ARMS:
        raise ValueError("Invalid budget, start or strategy")
    pool = sorted(set(vectors) - {start})
    Random(seed).shuffle(pool)
    parent = start
    scores = {start: observe(start)}

    def estimate(candidate: str) -> float:
        weights = [1 + int(strategy == "failure" and not ok) for ok in scores[parent]]
        total = norm = 0.0
        for name, grades in scores.items():
            similarity = 1 / (1 + math.dist(vectors[candidate], vectors[name]))
            total += similarity * sum(w for w, ok in zip(weights, grades, strict=True) if ok)
            norm += similarity
        return total / norm

    while len(scores) < slots:
        candidate = (pool[0] if strategy == "random" or len(scores) == 1
                     else max(pool, key=estimate))
        pool.remove(candidate)
        grades = observe(candidate)
        old = scores[parent]
        scores[candidate] = grades
        if sum(grades) > sum(old) and all(b or not a for a, b in zip(old, grades, strict=True)):
            parent = candidate
    return Selection(tuple(scores), parent)


def benchmark(*, token_cap: int = 4 * RESERVE, seeds: int = 20,
              cohort: str = "complete") -> dict:
    """Deterministic five-fold replay. Full log cost is charged even for hidden tasks."""
    if token_cap < RESERVE or seeds < 1:
        raise ValueError("Reserve at least one evaluation and one ordering")
    if cohort not in ("complete", "designer_answered"):
        raise ValueError("Unknown cohort")
    vectors, grades, tokens, outages = {}, {}, {}, {}
    ids = [t.task_id for t in TASKS]
    excluded = set()
    for path in sorted(FIXTURE_CACHE.glob("*.json")):
        raw = json.loads(path.read_text(encoding="utf-8"))
        name = raw["genome_hash"]
        genome = Genome.from_canonical(raw["genome"])
        rows = raw["results"]
        if (name in grades or genome.genome_hash() != name
                or [r["task_id"] for r in rows] != ids
                or any(type(r["correct"]) is not bool for r in rows)
                or not 0 < accounting.tokens_in(raw) <= RESERVE):
            raise ValueError(f"Invalid or out-of-budget archive row: {path.name}")
        outages[name] = {r["task_id"] for r in rows if r["infrastructure"]}
        if name == START or cohort == "complete":
            excluded.update(outages[name])
        grades[name] = tuple(r["correct"] and not r["infrastructure"] for r in rows)
        tokens[name] = accounting.tokens_in(raw)
        vectors[name] = features(genome)
    if START not in vectors:
        raise ValueError("Missing designer baseline")
    # In the sensitivity analysis a candidate outage counts as no success.
    keep = [i for i, ref in enumerate(ids) if ref not in excluded]
    if len(keep) < 5:
        raise ValueError("Insufficient complete tasks")
    ids = [ids[i] for i in keep]
    grades = {k: tuple(v[i] for i in keep) for k, v in grades.items()}
    # Scale only by structural features. No accuracy or cost in the candidate ordering.
    scales = [max(col) - min(col) or 1 for col in zip(*vectors.values(), strict=True)]
    scaled = {key: tuple(float(x / s) for x, s in zip(vec, scales, strict=True))
              for key, vec in vectors.items()}
    slots = min(len(scaled), token_cap // RESERVE)
    runs = []
    for fold in range(5):
        train = [i for i in range(len(ids)) if i % 5 != fold]
        test = [i for i in range(len(ids)) if i % 5 == fold]
        visible = {k: tuple(v[i] for i in train) for k, v in grades.items()}
        for seed in range(seeds):
            for arm in ARMS:
                outcome = choose(scaled, START, visible.__getitem__,
                                 slots=slots, seed=seed, strategy=arm)
                chosen = grades[outcome.winner]
                runs.append({
                    "fold": fold, "seed": seed, "strategy": arm,
                    "path": list(outcome.path), "winner": outcome.winner,
                    "tokens": sum(tokens[key] for key in outcome.path),
                    "provider_failures": sum(len(outages[k].intersection(ids))
                                             for k in outcome.path),
                    "held_out": [ids[i] for i in test],
                    "held_out_unanswered": sum(ids[i] in outages[outcome.winner] for i in test),
                    "right": sum(chosen[i] for i in test),
                    "lost": sum(grades[START][i] and not chosen[i] for i in test),
                })
    summary = {}
    for arm in ARMS:
        subset = [r for r in runs if r["strategy"] == arm]
        summary[arm] = {
            "held_out_correct": sum(r["right"] for r in subset),
            "held_out_attempts": seeds * len(ids),
            "unanswered": sum(r["held_out_unanswered"] for r in subset),
            "regressions": sum(r["lost"] for r in subset),
            "mean_tokens_per_search": round(mean(r["tokens"] for r in subset), 1),
        }
    return {"cohort": cohort, "networks": len(grades), "tasks": len(ids), "token_cap": token_cap,
            "excluded": sorted(excluded), "reservation": RESERVE, "slots": slots, "seeds": seeds,
            "designer_correct": sum(grades[START]), "summary": summary, "runs": runs}
