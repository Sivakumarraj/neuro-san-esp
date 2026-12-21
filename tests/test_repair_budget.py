import pytest

from esp.repair.archive import benchmark, choose


def test_score_hidden_until_charged_and_no_holdout_in_search():
    features = {"base": (0,), "a": (1,), "b": (2,), "c": (3,)}
    seen = []

    def observe(name):
        seen.append(name)
        return (False, True) if name == "base" else (True, True)

    for strategy in ("failure", "uniform", "random"):
        seen.clear()
        result = choose(features, "base", observe, slots=3, seed=123, strategy=strategy)
        assert len(set(seen)) == len(seen) == 3
        assert seen[0] == "base"
        assert result.winner == seen[1]
        assert result.path == tuple(seen)
        seen.clear()
        with pytest.raises(ValueError):
            choose(features, "base", observe, slots=0, seed=123, strategy=strategy)
        assert not seen


def test_the_same_request_and_token_caps_apply_to_every_arm():
    result = benchmark(seeds=3)
    assert result["networks"] == 12
    assert result["tasks"] == 13
    assert result["excluded"] == ["T03", "T06", "T07", "T08"]
    assert len(result["runs"]) == 3 * 5 * 3
    for row in result["runs"]:
        assert row["tokens"] <= result["token_cap"]
        assert len(row["path"]) == 4
        assert row["winner"] in row["path"]
    for seed in range(3):
        for fold in range(5):
            runs = [r for r in result["runs"] if r["seed"] == seed and r["fold"] == fold]
            assert len({tuple(r["path"][:2]) for r in runs}) == 1
    with pytest.raises(ValueError):
        benchmark(token_cap=239999)


def test_designer_answered_sensitivity_counts_provider_failures_separately():
    result = benchmark(seeds=2, cohort="designer_answered")
    assert result["excluded"] == ["T08"]
    assert result["designer_correct"] == 14
    assert result["tasks"] == 16
    assert any(row["provider_failures"] > 0 for row in result["runs"])
    for row in result["runs"]:
        assert row["right"] + row["held_out_unanswered"] <= len(row["held_out"])
        assert row["tokens"] <= result["token_cap"]
