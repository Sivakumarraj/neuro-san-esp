import json

from esp.eval.counterfactual import check_worlds
from esp.repair.replay import replay
from scripts import repair_experiment


def test_replay_is_paired_and_unseen_pair_rule_stays_disabled():
    report = replay(budget=2, seeds=4)
    for model in ("designer", "2cc4"):
        result = report[model]
        assert result["train_runs"] == 200
        assert result["test_runs"] == 80
        assert result["directed"]["lost"] == 0
        assert result["directed"]["gained"] > 0
        assert "pair" not in result["directed"]["routes"]
        assert len(result["random"]) == 4
        assert result["always"]["right"] >= result["directed"]["right"]
        assert result["directed"]["right"] == (
            result["original"]["right"] + result["directed"]["gained"]
        )
    assert report["designer"]["original"]["right"] == 60
    assert report["2cc4"]["original"]["right"] == 72
    assert report["designer"]["always"]["right"] == 76
    assert report["2cc4"]["always"]["right"] == 79


def test_new_worlds_are_scored_separately():
    result = check_worlds()
    assert result["worlds"] >= 3
    assert result["checked"] > 10
    assert result["failed"] == []
    assert result["kinds"].keys() == {"difference", "depot", "pair"}


def test_cli_report_round_trip(tmp_path, capsys):
    path = tmp_path / "results.json"
    repair_experiment.main(["benchmark", "--out", str(path), "--seeds", "2"])
    data = json.loads(path.read_text())
    assert data["new_network_calls"] == 0
    assert "archive" in data and "replay" in data
    assert data["counterfactual"]["failed"] == []
    capsys.readouterr()
    repair_experiment.main(["report", "--out", str(path)])
    assert "2cc4" in capsys.readouterr().out


def test_accounting_and_recorded_cases():
    report = replay(seeds=1)
    designer = report["designer"]
    assert designer["shared_log_usage"]["judge"]["tokens"] == 1030623
    assert report["2cc4"]["shared_log_usage"]["fresh"]["tokens"] == 267369
    audit = designer["audit"]
    for ref, old, new in [("J004", "500", "90875"), ("F11", "3125", "161250")]:
        entries = [row for row in audit if row["task_id"] == ref]
        assert len(entries) == 2
        assert all(row["original"] == old and row["reply"] == new for row in entries)
        assert all(len(row["evidence"]) == 2 for row in entries)


def test_mixed_or_repeated_reports_are_rejected(tmp_path):
    import pytest

    from esp.repair.replay import inspect_log
    path = tmp_path / "log.jsonl"
    row = {"genome_hash": "a", "repeat": 0, "tokens": 40, "listed_cost": 1,
           "results": [{"task_id": "T01", "infrastructure": False}]}
    for second in (row, {**row, "genome_hash": "b", "repeat": 1}):
        path.write_text(json.dumps(row) + "\n" + json.dumps(second))
        with pytest.raises(ValueError):
            inspect_log(path, ["T01"])
