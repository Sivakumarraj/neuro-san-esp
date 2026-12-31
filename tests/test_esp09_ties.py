from esp.ties import choose, study


def test_only_ties_and_fallback():
    preds = {
        k: dict(score=s, spread=0.0, distance=1.0)
        for k, s in zip("abc", [0.1, 0.8, 0.8], strict=True)
    }
    assert choose(preds, False, 10)[0] == "b"
    assert {choose(preds, True, n)[0] for n in range(20)} == {"b", "c"}
    preds["b"]["spread"] = 0.2
    assert choose(preds, True, 10)[0] == "a"


def test_frozen_final_and_budget():
    d = study(965)
    assert d == study(965)
    a, b, c = d["arms"].values()
    assert a["path"][0]["pool"] == b["path"][0]["pool"]
    for arm in (a, b, c):
        assert len(arm["search"]) == 16
        assert (
            max(r["score"] for r in arm["search"].values()) == arm["search"][arm["winner"]]["score"]
        )
        assert len(arm["final"]["answers"]) == 48
        assert set(list(arm["search"])[:4]) == {"10000", "00100", "00010", "00001"}
    for r in d["audit"]:
        assert len(r["ties"]) > 1 and r["first"] == r["ties"][0]
