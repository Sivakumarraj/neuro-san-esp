"""Exercise reviewer-key handling without calling model providers."""

import json
import os
import re
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from apps.web import byok, serve

INVITE = {"Authorization": "Bearer reviewer-invite"}
CASES = [
    ("gemini", "google-review-test-value", "GOOGLE_API_KEY"),
    ("openai", "openai-review-test-value", "OPENAI_API_KEY"),
    ("anthropic", "sk-ant-review-test-value", "ANTHROPIC_API_KEY"),
    ("openrouter", "sk-or-review-test-value", "OPENROUTER_API_KEY"),
]


@pytest.fixture
def reviewer(monkeypatch):
    monkeypatch.setattr(serve, "ACCESS_TOKEN", "reviewer-invite")
    monkeypatch.setattr(serve, "SPEND_FILE", None)
    monkeypatch.setattr(serve, "_spend_day", {"day": None})
    monkeypatch.setattr(serve, "_asked", {"count": 0})
    monkeypatch.setattr(serve, "_measured", {"count": 0})
    monkeypatch.setattr(serve, "_recent", {})
    return TestClient(serve.build_app(reviewer_keys=True))


@pytest.mark.parametrize(("provider", "key", "key_name"), CASES)
def test_review_request_uses_one_provider_without_inheriting_credentials(
    reviewer, monkeypatch, provider, key, key_name
):
    monkeypatch.setenv("OPENAI_API_KEY", "operator-credential")
    monkeypatch.setenv("GOOGLE_API_KEYS", "operator-keyring")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example.test")
    mock_calls = []

    def spawn(argv, **kwargs):
        mock_calls.append(argv)
        assert key not in argv
        assert key not in kwargs["env"].values()
        assert "OPENAI_API_KEY" not in kwargs["env"]
        assert "GOOGLE_API_KEYS" not in kwargs["env"]
        assert kwargs["env"]["HTTPS_PROXY"] == "http://proxy.example.test"
        assert byok.PROVIDERS[provider][0] == key_name
        assert json.loads(kwargs["input"]) == {
            "provider": provider, "key": key, "network": "designer", "question": "A question"
        }
        return subprocess.CompletedProcess(argv, 0, '{"answer":"Meridian","model_calls":1}')

    monkeypatch.setattr(byok.subprocess, "run", spawn)
    data = {"provider": provider, "key": key, "network": "designer", "question": "A question"}
    assert reviewer.post("/ask", json=data).status_code == 401
    response = reviewer.post("/ask", json=data, headers=INVITE)
    assert response.status_code == 200
    assert response.json()["answer"] == "Meridian"
    assert response.headers["cache-control"] == "no-store"
    assert key not in response.text
    assert len(mock_calls) == 1


def test_reviewer_mode_keeps_replay_and_blocks_measurement(reviewer):
    assert reviewer.get("/health").json()["mode"] == "reviewer-keys"
    assert reviewer.get("/").status_code == 200
    assert reviewer.get("/assets/byok.js").status_code == 200
    assert reviewer.get("/api/reviewer-example").json()["question"]
    assert reviewer.post("/api/measure", headers=INVITE, json={}).status_code == 404
    assert reviewer.get("/replay").status_code == 200


def test_invalid_payload_keeps_the_credential_out_of_errors(reviewer):
    key = "review-test-secret-value"
    response = reviewer.post("/ask", json={"provider": "other", "key": key, "network": "designer",
                                            "question": "A question"}, headers=INVITE)
    assert response.status_code == 422
    assert key not in response.text


def test_reviewer_mode_requires_invitation(monkeypatch):
    monkeypatch.setattr(serve, "ACCESS_TOKEN", "")
    with pytest.raises(ValueError, match="ESP_WEB_TOKEN"):
        serve.build_app(reviewer_keys=True)


@pytest.mark.parametrize(("provider", "key", "key_name"), CASES)
def test_worker_renders_only_the_selected_providers_model(monkeypatch, provider, key, key_name):
    from esp.eval import runner

    model = byok.PROVIDERS[provider][1]

    def render(genome):
        assert set(re.findall(r'"model_name"\s*:\s*"([^"]+)"', genome.to_hocon())) == {model}
        assert os.environ[key_name] == key
        assert key not in genome.to_hocon()
        return serve.ROOT / "example.hocon"

    def evaluate(_path, _tasks, **_kwargs):
        item = SimpleNamespace(status="attempted", infrastructure=False, answer=f"An answer {key}")
        return SimpleNamespace(results=[item], requests=2, tokens=18, seconds=1)

    monkeypatch.setattr(runner, "write_network", render)
    monkeypatch.setattr(runner, "run_suite", evaluate)
    with patch.dict(os.environ):
        result = byok.run(provider, key, "2cc4", "A question")
    assert result["model"] == model
    assert result["answer"] == "An answer [redacted]"
