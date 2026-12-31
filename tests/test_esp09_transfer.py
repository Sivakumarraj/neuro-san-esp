import pytest

from research import transfer as t


def test_transfer_split_is_strict():
    parts = t.design()
    keys = set()
    jobs = set()
    for name, panels in parts.items():
        for seed, group in panels:
            assert len(set(group)) == 6 and not keys.intersection(group)
            keys.update(group)
            assert all((t.network(k).depth() >= 4) == (name == "evaluation") for k in group)
            batch = t.tasks(seed, "search")
            assert not jobs.intersection(batch)
            jobs.update(batch)
    assert len(keys) == 198 and len(jobs) == 792


def test_disagreement_and_abstention():
    preds = {"neighbor": [0.2, 0.7], "mean": [0.1, 0.5]}
    assert t.disagreement(preds) == pytest.approx(0.1)
    assert t.risk([{"spread": 0.2, "miss": True}, {"spread": 0.05, "miss": False}], 0.1) == {
        "accepted": 1,
        "misses": 0,
        "risk": 0.0,
        "coverage": 0.5,
    }
    assert t.risk([{"spread": 0.2, "miss": True}], 0.1)["risk"] is None
