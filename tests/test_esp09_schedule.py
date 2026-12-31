import random

import pytest

from esp import schedule as s
from esp.study import network


def test_feasible_and_optimal():
    # Touching endpoints are legal. Highest reward alone is suboptimal.
    job = ((0, 4, 9), (0, 2, 6), (2, 4, 6))
    assert s.optimum(job) == 12
    assert s.execute("11100", job) == (12, 4)
    for seed in range(20):
        job = s.case(seed)
        assert s.optimum(job) == s.enumerate_best(job)
        assert 0 < s.execute("12300", job)[0] <= s.optimum(job)


def test_budget_and_transfer(monkeypatch):
    assert len(s.TRAIN) == 50 and len(s.CHAINS) == 10
    assert all(network(k).depth() < 4 for k in s.TRAIN)
    assert all(network(k).depth() == 4 for k in s.CHAINS)
    seen = []
    original = s.score

    def record(k, jobs):
        seen.append((k, len(jobs)))
        return original(k, jobs)

    monkeypatch.setattr(s, "score", record)
    d = s.study(25)
    assert [size for k, size in seen[:64]] == [24] * 64
    assert all(size != 24 for k, size in seen[64:])
    assert sum(size * 4 for k, size in seen if size == 32) == d["audit_calls"]
    for a in d["arms"].values():
        assert list(a["history"])[:4] == random.Random(25).sample(s.TRAIN, 4)
        assert len(a["history"]) == 16 and set(a["history"]) <= set(s.TRAIN)
        assert a["calls"] == 1536 and a["final"]["calls"] == 192
    assert set(d["chains"]) == set(s.CHAINS)
    assert len(d["audit"]) == 24
    assert s.summarize([d])["guided"]["calls"] == 1536


def test_resume_and_tampering(tmp_path):
    report = s.run(tmp_path, [22, 23])
    assert s.run(tmp_path, [22, 23]) == report
    (tmp_path / "22.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError):
        s.run(tmp_path, [22, 23])
