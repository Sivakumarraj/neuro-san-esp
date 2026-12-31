"""Controlled Boolean approval scenarios, independent from the search benchmark."""

import itertools
import json
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Situation:
    votes: tuple[int, ...]
    uncertainty: tuple[float, ...]
    replacement_probability: tuple[float, ...]
    target_probability: float
    budget: int
    costs: tuple[int, ...] = (1, 1, 1)


def trials():
    # The first two workers must both approve. A third emits nonbinding commentary.
    # Columns after Situation are hidden outcomes: retry results and final ground truth.
    return {
        "irrelevant": (
            Situation((0, 1, 0), (0.2, 0.1, 0.99), (0.9, 0.9, 0.5), 0.85, 1),
            (1, 1, 1),
            1,
        ),
        "confident": (
            Situation((1, 1, 1), (0.01, 0.4, 0.7), (0.1, 0.95, 0.5), 0.1, 1),
            (0, 1, 0),
            0,
        ),
        "single-insufficient": (
            Situation((0, 0, 1), (0.8, 0.7, 0.1), (0.95, 0.95, 0.5), 0.9, 1),
            (1, 1, 0),
            1,
        ),
        "joint": (Situation((0, 0, 1), (0.8, 0.7, 0.1), (0.95, 0.95, 0.5), 0.9, 2), (1, 1, 0), 1),
        "harmful-retry": (
            Situation((1, 1, 1), (0.6, 0.2, 0.1), (0.3, 0.7, 0.5), 0.7, 1),
            (0, 1, 1),
            1,
        ),
        "fallback": (
            Situation((1, 0, 1), (0.3, 0.9, 0.4), (0.8, 0.95, 0.5), 0.9, 1, (2, 1, 1)),
            (1, 1, 1),
            1,
        ),
        "exhausted": (Situation((0, 1, 1), (0.7, 0.1, 0.2), (0.9, 0.9, 0.5), 0.9, 0), (1, 1, 1), 1),
        "misleading-estimate": (
            Situation((1, 1, 0), (0.3, 0.2, 0.4), (0.08, 0.9, 0.5), 0.05, 1),
            (0, 1, 0),
            1,
        ),
    }


def cost(state, actions):
    return sum(state.costs[i] for i in actions)


def options(state):
    return [
        a
        for n in range(4)
        for a in itertools.combinations(range(3), n)
        if cost(state, a) <= state.budget
    ]


def estimated(state, actions):
    p, q = (state.replacement_probability[i] if i in actions else state.votes[i] for i in (0, 1))
    t = state.target_probability
    return p * q * t + (1 - p * q) * (1 - t)


def policy(state, method, rng):
    allowed = [a for a in options(state) if 0 < len(a) <= 2]
    singles = [a for a in allowed if len(a) == 1]
    if method == "none" or not singles:
        return ()
    if method == "random":
        return rng.choice(singles)
    if method == "fixed":
        return singles[0]
    if method == "uncertainty":
        return max(singles, key=lambda a: state.uncertainty[a[0]])
    if method == "impact":
        return max(singles, key=lambda a: abs(estimated(state, a) - estimated(state, ())))
    if method not in ("pair-aware", "single-voi"):
        raise ValueError("Unknown policy")
    return max(
        [(), *(singles if method == "single-voi" else allowed)],
        key=lambda a: (estimated(state, a) - estimated(state, ())) / max(cost(state, a), 1),
    )


def evaluate():
    rows = []
    rng = random.Random(907)
    for name, (state, observed, truth) in trials().items():

        def correct(actions, state=state, observed=observed, truth=truth):
            return (
                int(all(observed[i] if i in actions else state.votes[i] for i in (0, 1))) == truth
            )

        for method in (
            "none",
            "random",
            "fixed",
            "uncertainty",
            "impact",
            "single-voi",
            "pair-aware",
            "oracle",
        ):
            actions = (
                max(options(state), key=lambda a: (correct(a), -cost(state, a)))
                if method == "oracle"
                else policy(state, method, rng)
            )
            rows.append(
                dict(
                    scenario=name,
                    method=method,
                    actions=actions,
                    budget=state.budget,
                    spend=cost(state, actions),
                    correct=correct(actions),
                    harmful=correct(()) and not correct(actions),
                )
            )
    return rows


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
