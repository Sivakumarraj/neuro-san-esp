from esp.decision_recovery import evaluate, trials


def test_decision_policy():
    rows = evaluate()
    assert rows == evaluate()
    assert {r["scenario"] for r in rows} == set(trials())
    assert len({r["method"] for r in rows}) == 8
    assert all(r["spend"] <= r["budget"] for r in rows)
    pairs = {r["method"]: r for r in rows if r["scenario"] == "joint"}
    assert pairs["pair-aware"]["correct"] and not pairs["single-voi"]["correct"]
    assert pairs["pair-aware"]["spend"] == 2
    assert any(r["harmful"] for r in rows)
    assert all(not r["spend"] for r in rows if r["scenario"] == "exhausted")
