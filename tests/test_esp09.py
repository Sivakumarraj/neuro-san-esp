import itertools

import pytest

from esp.lab import case, execute, genome, optimum, tasks
from esp.study import compare, rank_metrics


def test_network():
    job = (10, ((6, 13), (5, 10), (5, 10)))
    assert optimum(job) == 20
    assert execute((0, 0, 0, 0, 0), job)["value"] == 13
    result = execute((1, 0, 0, 0, 0), job)
    assert result["value"] == 20
    assert len(result["trace"]) == 2
    assert execute((1, 0, 0, 0, 0), job, fail=1)["value"] == 13
    assert execute((1, 0, 0, 0, 0), job, fail=1, retries=1)["value"] == 20
    assert genome((1, 0, 0, 0, 0)).depth() == 2
    for bad in [(0,), (0, 2, 0, 0, 0), (2, 0, 0, 0, 0), (True, 0, 0, 0, 0)]:
        with pytest.raises(ValueError):
            genome(bad)


def test_split_and_oracle():
    sets = [set(tasks(5, s)) for s in ("search", "audit", "test")]
    assert not any(a & b for a, b in itertools.combinations(sets, 2))
    for seed in range(10):
        budget, items = job = case(seed)
        assert optimum(job) == max(
            sum(v for _, v in group)
            for i in range(len(items) + 1)
            for group in itertools.combinations(items, i)
            if sum(w for w, _ in group) <= budget
        )


@pytest.mark.parametrize("seed", [12, 605])
def test_ranking_and_budget(seed):
    assert rank_metrics([1, 2, 3], [3, 2, 1])["spearman"] == pytest.approx(-1)
    assert rank_metrics([1, 1], [1, 2])["spearman"] is None
    with pytest.raises(ValueError):
        compare(1, 0)
    report = compare(seed, 3)
    assert report == compare(seed, 3)
    for arm in report["arms"].values():
        assert len(arm["search"]) == len(set(arm["search"])) == 11
    for r in report["rounds"]:
        assert not set(r["pool"]) & set(r["train"])
        assert r["choice"] in r["pool"]
        assert len(r["pool"]) == 6
        best = max(r["audit"][k] for k in r["pool"])
        assert r["miss"] == (best > r["audit"][r["choice"]])
        assert r["upgrade"] == (r["miss"] and best > r["audit"][r["incumbent"]])
