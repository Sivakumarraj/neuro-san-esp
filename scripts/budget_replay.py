"""One-step, fixed-model replay on the published Meridian cache. No live calls."""

import json
import random

from esp.eval import measurements
from esp.genome.mutations import InvalidMutant, mutate
from scripts.selection_ablation import pick


def cohort(rows):
    """Remove model mutations and undo the loader's fitness ordering."""
    model = next(r.genome.default_model for r in rows if r.origin == "seed:designer_shaped")
    return sorted(
        (r for r in rows if all((a.model or r.genome.default_model) == model
                                for a in r.genome.agents.values())),
        key=lambda r: r.genome_hash,
    )


def replay(rows, seed=42):
    pool = cohort(rows)
    rng = random.Random(seed)
    seeds = [r for r in pool if not r.evolved]
    designer = next(r for r in seeds if r.origin == "seed:designer_shaped")
    children = [r for r in pool if r.evolved]
    rng.shuffle(children)
    train = seeds + children[:-2]
    held = children[-2:]
    # Reconstruct possible one-mutation edges without consulting held fitness.
    # Parents compete on measured fitness. Only cached children can be replayed.
    candidates = []
    for parent in sorted(train, key=lambda r: -r.fitness):
        for _ in range(200):
            try:
                child, _ = mutate(parent.genome, rng)
            except InvalidMutant:
                continue
            for row in held:
                if row.genome_hash == child.genome_hash() and row not in candidates:
                    candidates.append(row)
        if len(candidates) == len(held):
            break
    if len(candidates) != 2:
        raise ValueError("Need two reachable held-out children for this split")
    index, gated, _ = pick(train, candidates, "measured", seed)
    choices = {"random": rng.choice(held), "evolution": candidates[0],
               "guided": candidates[0 if index is None else index]}
    return {
        "seed": seed, "initial": [r.genome_hash for r in train],
        "designer": designer.fitness, "initial_best": max(r.fitness for r in train),
        "choices": {k: r.genome_hash for k, r in choices.items()},
        "child_fitness": {k: r.fitness for k, r in choices.items()},
        "excluded": list(gated), "fallback": index is None,
    }


def compare(rows, seeds):
    """One new label per arm after the same eight initial measurements."""
    runs, skipped = [], []
    for seed in seeds:
        try:
            runs.append(replay(rows, seed))
        except ValueError as exc:
            if "reachable held-out" not in str(exc):
                raise
            skipped.append(seed)
    return {
        "runs": runs, "unreachable": skipped,
        "fallbacks": sum(r["fallback"] for r in runs),
        "mean_child": {
            arm: sum(r["child_fitness"][arm] for r in runs) / len(runs)
            for arm in ("random", "evolution", "guided") if runs
        },
    }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int)
    args = parser.parse_args()
    rows = measurements.load()
    if args.seeds is not None and args.seeds < 1:
        parser.error("Expected a positive seed count")
    print(json.dumps(compare(rows, range(args.seeds)) if args.seeds else replay(rows), indent=2))
