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


@pytest.mark.parametrize(("provider", "key"), [
    ("openai", "sk-ant-review-test-value"),
    ("openai", "sk-or-review-test-value"),
    ("gemini", "sk-proj-review-test-value"),
    ("openai", "AIza-review-test-value"),
])
def test_wrong_provider_key_never_reaches_worker(reviewer, provider, key):
    with patch.object(byok, "ask", return_value={"status": "provider_error"}) as worker:
        response = reviewer.post("/ask", headers=INVITE, json={
            "provider": provider, "key": key, "network": "designer", "question": "Who?"
        })
    worker.assert_not_called()
    assert response.status_code == 400
    assert key not in response.text


@pytest.mark.parametrize(("status", "code"), [
    ("quota", 429), ("timeout", 504), ("provider_error", 502)
])
def test_reviewer_worker_errors_are_sanitized(reviewer, status, code):
    key = "openai-review-test-value"
    with patch.object(byok, "ask", return_value={"status": status, "detail": key}):
        response = reviewer.post("/ask", headers=INVITE, json={
            "provider": "openai", "key": key, "network": "designer", "question": "Who?"
        })
    assert response.status_code == code
    assert key not in response.text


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
    # Clearing and restoring the native Windows environment drops empty
    # values, including Git's inherited GIT_CONFIG_VALUE_* entries.
    with patch.object(os, "environ", os.environ.copy()):
        result = byok.run(provider, key, "2cc4", "A question")
    assert result["model"] == model
    assert result["answer"] == "An answer [redacted]"


def test_isolated_worker_can_actually_import_asyncio_on_windows(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "operator-secret")
    real_run = subprocess.run

    def probe(argv, **kwargs):
        code = ("import asyncio,os,json; "
                "assert 'GOOGLE_API_KEY' not in os.environ; "
                "print(json.dumps({'status':'ok'}))")
        return real_run([argv[0], "-c", code], **kwargs)

    monkeypatch.setattr(byok.subprocess, "run", probe)
    assert byok.ask("gemini", "not-a-key", "2cc4", "test") == {"status": "ok"}


def test_review_scores_full_reply_and_rejects_denial(monkeypatch):
    from esp.eval import runner
    from esp.eval.tasks import TASKS

    def measure(path, tasks, **kwargs):
        answer = "not " + TASKS[0].answer
        assert kwargs["answer_limit"] is None
        result = SimpleNamespace(status="attempted", infrastructure=False, answer=answer)
        return SimpleNamespace(results=[result], requests=2, tokens=30, seconds=1)

    monkeypatch.setattr(runner, "write_network", lambda genome: serve.ROOT / "x.hocon")
    monkeypatch.setattr(runner, "run_suite", measure)
    with patch.object(os, "environ", os.environ.copy()):
        result = byok.run("gemini", "not-a-key", "2cc4", TASKS[0].question)
    assert result["correct"] is False


def test_local_model_requires_invite_and_no_provider_secret(reviewer, monkeypatch):
    monkeypatch.setattr(byok, "local_answer", lambda q, width: {"answer": "A", "model_calls": 1})
    body = {"question": "Who manages D08?"}
    assert reviewer.post("/api/local", json=body).status_code == 401
    invalid = reviewer.post("/api/local", json={**body, "key": "unused"}, headers=INVITE)
    assert invalid.status_code == 422
    response = reviewer.post("/api/local", json=body, headers=INVITE)
    assert response.json()["answer"] == "A"
    assert response.headers["cache-control"] == "no-store"


def test_search_is_private_local_and_credential_free(reviewer, monkeypatch):
    assert reviewer.post("/api/search", json={}).status_code == 401
    assert reviewer.post("/api/search", json={"key": "no"}, headers=INVITE).status_code == 422
    monkeypatch.setattr(byok, "search", lambda: {"candidates": 25, "model_calls": 0})
    assert reviewer.post("/api/search", json={}, headers=INVITE).json()["candidates"] == 25


def test_local_failure_is_sanitized_and_releases_slot(reviewer, monkeypatch):
    def broken(*args):
        raise RuntimeError("secret details")

    monkeypatch.setattr(byok, "local_answer", broken)
    for _ in range(2):
        failure = reviewer.post("/api/local", json={"question": "test"}, headers=INVITE)
        assert failure.status_code == 503
        assert "secret details" not in failure.text


def test_key_in_question_is_never_forwarded(reviewer):
    key = "openai-review-test-value"
    body = dict(provider="openai", network="designer", key=key, question="Check " + key)
    with patch.object(byok, "ask", return_value={"status": "provider_error"}) as worker:
        result = reviewer.post("/ask", headers=INVITE, json=body)
    assert result.status_code == 400 and key not in result.text
    worker.assert_not_called()


def test_unknown_reviewer_fields_are_not_echoed(reviewer):
    secret = "private-review-test-value"
    result = reviewer.post("/api/local", headers=INVITE, json={"question": "Q", secret: 1})
    assert result.status_code == 422 and secret not in result.text
