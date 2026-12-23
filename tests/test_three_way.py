import json

import pytest

from scripts import three_way as pilot


def test_equal_budget_and_resume(tmp_path, monkeypatch):
    monkeypatch.setattr(pilot, "pick", lambda *args: (None, ["tokens", "accuracy"], None))
    calls = []

    def ask(genome, task):
        if len(calls) == 5 and not interrupted:
            return {"status": "quota"}
        calls.append((genome.genome_hash(), task.task_id))
        return pilot.simulate(genome, task)

    interrupted = False
    with pytest.raises(SystemExit, match="quota"):
        pilot.run(tmp_path, 42, ask, False)
    interrupted = True
    report = pilot.run(tmp_path, 42, ask, False)
    assert len(calls) == len(set(calls)) <= 300
    assert report["failures"] == {"quota": 1}
    assert report["totals"]["attempts"] == len(calls) + 1
    assert [g for g, _ in calls[:8]] == [g for g, _ in reversed(calls[8:16])]
    for control in ("designer", "solo"):
        assert report["arms"][control]["winner"] in report["initial"]
        assert len(report["arms"][control]["judge"]["correct"]) == 20
    assert len(report["initial"]) == 8
    assert report["fallbacks"] == 4
    assert set(report["arms"]) == {*pilot.ARMS, "designer", "solo"}
    for name in pilot.ARMS:
        arm = report["arms"][name]
        assert len(set(arm["search"])) == 12
        assert arm["search"][:8] == report["initial"]
        assert arm["winner"] in arm["search"]
        assert len(arm["judge"]["correct"]) == 20
    assert report["arms"]["guided"] == report["arms"]["evolution"]
    assert pilot.run(tmp_path, 42, None, False) == report
    assert json.loads((tmp_path / "report.json").read_text()) == report
    with pytest.raises(SystemExit, match="protocol"):
        pilot.run(tmp_path, 43, None, False)


def test_different_splits():
    assert len(pilot.SEARCH) == 10
    assert len(pilot.HOLDOUT) == 20
    assert not {t.question for t in pilot.SEARCH} & {t.question for t in pilot.HOLDOUT}


def test_bad_genome_stops(tmp_path):
    with pytest.raises(SystemExit, match="mismatch"):
        pilot.run(tmp_path, 42, lambda g, t: dict(pilot.simulate(g, t), genome_hash="bad"), False)


def test_worker_forwards_candidate_without_exposing_key(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from esp.eval import runner

    g = pilot.initial(42)[0]
    task = pilot.SEARCH[0]
    for name in (
        "GOOGLE_API_KEY",
        "ESP_PROVIDER",
        "ESP_DEFAULT_MODEL",
        "ESP_MODEL_TIERS",
        "ESP_PIN_MODELS",
        "ESP_SEARCH_RESULTS",
        "ESP_MAX_STEPS",
        "ESP_MAX_EXECUTION_SECONDS",
    ):
        monkeypatch.setenv(name, "test")
    monkeypatch.setattr(runner, "NETWORK_DIR", tmp_path)

    def fake(path, tasks, **kwargs):
        assert kwargs["benchmark"] is True
        assert g.genome_hash() in path
        assert tasks[0].question == task.question
        item = SimpleNamespace(answer=task.answer, status="ok", infrastructure=False)
        return SimpleNamespace(results=[item], requests=4, seconds=1, tokens=20)

    monkeypatch.setattr(runner, "run_suite", fake)
    row = pilot.byok.run(
        "gemini", "dummy-secret", g.genome_hash(), task.question, candidate=g.canonical()
    )
    assert row["genome_hash"] == g.genome_hash()
    assert "dummy-secret" not in json.dumps(row)
    with pytest.raises(ValueError, match="mismatch"):
        pilot.byok.run("gemini", "dummy-secret", "other", task.question, candidate=g.canonical())


def test_cli_offline(monkeypatch, capsys):
    monkeypatch.setattr(pilot, "getpass", lambda *_: pytest.fail("unexpected key prompt"))
    monkeypatch.setattr(pilot.byok, "ask", lambda *a, **kw: pytest.fail("unexpected live request"))
    pilot.main([])
    assert "300" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        pilot.main(["--live"])


def test_random_search_is_independent_of_parent_order():
    from types import SimpleNamespace

    history = [SimpleNamespace(genome=g) for g in pilot.initial(42)]
    first = pilot.proposals(history, 43, True)
    second = pilot.proposals(history[::-1], 43, True)
    assert [r.genome.genome_hash() for r in first] == [r.genome.genome_hash() for r in second]


def test_live_cli_mocked(tmp_path, monkeypatch):
    from pathlib import Path

    monkeypatch.setattr(pilot, "RUNS", tmp_path)
    monkeypatch.setattr(pilot, "pick", lambda *args: (1, [], None))
    monkeypatch.setattr(pilot, "getpass", lambda *args: "placeholder-test-secret")
    monkeypatch.setattr(pilot, "key_problem", lambda *args: "")
    seen = []

    def fake(provider, key, network, question, *, candidate):
        assert provider == "gemini" and key == "placeholder-test-secret"
        assert pilot.Genome.from_canonical(candidate).genome_hash() == network
        seen.append((network, question))
        return dict(
            provider=provider,
            genome_hash=network,
            model=pilot.MODEL,
            tokens=50,
            model_calls=2,
            answer="not stated",
        )

    monkeypatch.setattr(pilot.byok, "ask", fake)
    pilot.main(["--live", "--free-tier-confirmed"])
    monkeypatch.setattr(pilot, "getpass", lambda *_: pytest.fail("unneeded credential"))
    pilot.main(["--live", "--free-tier-confirmed"])
    assert len(set(seen)) == len(seen) <= 300
    for path in Path(tmp_path).rglob("*.json"):
        assert "placeholder-test-secret" not in path.read_text("utf8")
    report = json.loads((tmp_path / "gemini/42/report.json").read_text())
    assert report["totals"]["model_calls"] == len(seen) * 2
    assert not report["simulated"]


def test_usage_stop_and_integrity(tmp_path):
    limits = dict(pilot.DEFAULT_LIMITS, attempts=2)
    with pytest.raises(SystemExit, match="attempts limit"):
        pilot.run(tmp_path, 42, pilot.simulate, False, limits)
    assert len(list(tmp_path.glob("attempt-*.json"))) == 2
    with pytest.raises(SystemExit, match="attempts limit"):
        pilot.run(tmp_path, 42, None, False, limits)
    path = tmp_path / "attempt-000001.json"
    row = json.loads(path.read_text("utf8"))
    row["data"]["answer"] = "altered"
    pilot.save(path, row)
    with pytest.raises(SystemExit, match="Checkpoint mismatch"):
        pilot.run(tmp_path, 42, None, False, limits)


def test_analysis(tmp_path, monkeypatch):
    from scripts import pilot_analysis

    monkeypatch.setattr(pilot, "pick", lambda *args: (None, ["tokens", "accuracy"], None))
    report = pilot.run(tmp_path, 42, pilot.simulate, False)
    loaded = pilot_analysis.read(tmp_path, 42, True)
    summary = pilot_analysis.analyse([loaded])
    with pytest.raises(ValueError, match="common protocol"):
        pilot_analysis.analyse([loaded, dict(loaded, seed=43, common_protocol="changed")])
    assert summary["paired_guided_minus"]["evolution"]["fitness"]["ties"] == 1
    assert summary["fallbacks"] == 4
    with pytest.raises(ValueError):
        pilot_analysis.analyse([loaded, loaded])
    report["seed"] = 43
    pilot.save(tmp_path / "report.json", report)
    with pytest.raises(ValueError):
        pilot_analysis.read(tmp_path, 43, True)


@pytest.mark.parametrize("metric", ["model_calls", "tokens"])
def test_usage_limits_persist(tmp_path, metric):
    limits = dict(pilot.DEFAULT_LIMITS, **{metric: 1})

    def ask(g, t):
        return dict(pilot.simulate(g, t), model_calls=2)

    with pytest.raises(SystemExit, match=metric):
        pilot.run(tmp_path, 42, ask, False, limits)
    with pytest.raises(SystemExit, match=metric):
        pilot.run(tmp_path, 42, None, False, limits)
    assert len(list(tmp_path.glob("attempt-*.json"))) == 1


def test_seed_inference_drops_ties_and_adjusts_family():
    from scripts.pilot_analysis import inference

    results = inference({"same": [0] * 10, "wins": [1] * 8 + [0, 0]})
    assert results["same"]["win_fraction_95"] is None
    assert results["same"]["p_holm"] == 1
    assert results["wins"]["decisive"] == 8
    assert results["wins"]["p_holm"] == pytest.approx(2 * 2 / 256)
    assert results["wins"]["win_fraction_95"][1] == 1


def test_review_limits_do_not_change_the_frozen_candidate_worker(monkeypatch):
    from types import SimpleNamespace

    sent = []

    def capture(command, **kwargs):
        sent.append((json.loads(kwargs["input"]), kwargs["env"]["ESP_ATTEMPT_CAP"]))
        return SimpleNamespace(returncode=0, stdout='{"status":"quota"}')

    monkeypatch.setattr(pilot.byok.subprocess, "run", capture)
    pilot.byok.ask("gemini", "dummy", "digest", "question", candidate={"a": 1})
    pilot.byok.ask("gemini", "dummy", "designer", "question", limit=5)
    assert sent[0][0]["candidate"] == {"a": 1}
    assert sent[0][1] == "0"
    assert "candidate" not in sent[1][0]
    assert sent[1][1] == "5"
