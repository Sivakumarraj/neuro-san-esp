"""The public surface. It is the only part a stranger ever touches.

Everything else in this repository fails privately -- a bad wake costs a wake.
This fails in front of whoever was sent the link, and it spends the day's
provider budget while doing it, so the properties worth pinning are the ones
that keep a visitor from being lied to or from emptying the quota.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "apps" / "web"))

serve = pytest.importorskip("serve")
pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(serve, "_asked", {"count": 0})
    monkeypatch.setattr(serve, "_recent", {})
    monkeypatch.setattr(serve, "SPEND_FILE", None)
    return TestClient(serve.build_app())


def test_the_page_loads_without_a_provider_call(client):
    """Rendering must not cost anything. A page that spends a request to draw
    itself empties the day's budget on crawlers alone."""
    response = client.get("/")
    assert response.status_code == 200
    assert "Meridian" in response.text


def test_replay_only_serves_recorded_results_without_live_routes():
    client = TestClient(serve.build_app(replay_only=True))
    page = client.get("/")
    assert page.status_code == 200
    assert "187/200" in page.text and "151/188" in page.text
    assert "12 unrecorded" in page.text
    assert client.get("/health").json()["mode"] == "replay"
    assert client.post("/ask", json={"question": "example"}).status_code == 404
    assert client.post("/api/measure", json={"networks": ["example"]}).status_code == 404


def test_the_question_body_is_actually_parsed(client, monkeypatch):
    """The regression this file exists for.

    serve.py uses `from __future__ import annotations`, so every annotation is a
    string FastAPI resolves against module globals. With the request model
    defined inside build_app() it is invisible there, FastAPI silently
    reclassifies the body as a query parameter, and every ask returns 422
    complaining about a missing query field -- which points nowhere near the
    cause. Caught by calling it, not by reading it.
    """
    monkeypatch.setattr(serve, "_ask", lambda *a: ("J. Vasquez", {}, 1.0))
    response = client.post("/ask", json={"question": "who manages D08?"})
    assert response.status_code == 200, response.text
    assert response.json()["answer"] == "J. Vasquez"


def test_a_graded_question_is_graded_in_front_of_the_visitor(client, monkeypatch):
    """Claiming correctness without showing what was expected is the same as
    not claiming it."""
    from esp.eval.tasks import TASKS

    task = TASKS[0]
    monkeypatch.setattr(serve, "_ask", lambda *a: (task.answer, {}, 1.0))
    body = client.post("/ask", json={"question": task.question}).json()
    assert body["expected"] == task.answer
    assert body["correct"] is True


def test_a_wrong_answer_is_reported_wrong(client, monkeypatch):
    from esp.eval.tasks import TASKS

    task = TASKS[0]
    monkeypatch.setattr(serve, "_ask", lambda *a: ("somebody else", {}, 1.0))
    body = client.post("/ask", json={"question": task.question}).json()
    assert body["correct"] is False


def test_an_ungraded_question_claims_nothing(client, monkeypatch):
    """Most questions have no ground truth. The page must not imply one."""
    monkeypatch.setattr(serve, "_ask", lambda *a: ("a plausible answer", {}, 1.0))
    body = client.post("/ask", json={"question": "what is the weather"}).json()
    assert body["expected"] is None
    assert body["correct"] is None


def test_a_provider_failure_does_not_500_the_page(client, monkeypatch):
    """A 429 is the expected failure here, not an exceptional one. It should
    read as a quota message, not as a crash."""
    def boom(*a):
        raise OSError("429 RESOURCE_EXHAUSTED")

    monkeypatch.setattr(serve, "_ask", boom)
    response = client.post("/ask", json={"question": "anything"})
    assert response.status_code == 502
    assert "429" in response.json()["error"]


@pytest.mark.parametrize("reply, hint", [
    ("No fully-specified LLM found in llm_config or fallbacks. Missing provider driver.",
     "Could not initialize"),
    ("Rate limit exceeded: free-models-per-day", "limit is used up"),
    ("Error from Coordinator: Agent stopped due to exception Error calling model "
     "'gemini-3.5-flash' (UNAUTHENTICATED): 401 UNAUTHENTICATED.", "rejected the key"),
    ("Error from Coordinator: Agent stopped due to exception 429 RESOURCE_EXHAUSTED",
     "limit is used up"),
    ("Error from Coordinator: Agent stopped due to exception 404 NOT_FOUND", "make probe"),
    # neuro-san's own wording when it swaps out a rejected key or an empty balance.
    ("\nA value for the ANTHROPIC_API_KEY environment variable must be correctly set in the "
     "neuro-san\nserver or run-time environment in order to use this agent network.",
     "out of credit"),
])
def test_an_agent_failure_is_an_error_not_an_answer(client, monkeypatch, reply, hint):
    """neuro-san returns an agent's failure as the reply text. It reached the
    page under a 200, as the network's answer, and nothing said to fix .env."""
    monkeypatch.setattr(serve, "_ask", lambda *a: (reply, {}, 1.0))
    response = client.post("/ask", json={"question": "anything"})
    assert response.status_code == 502
    error = response.json()["error"]
    assert hint in error
    assert reply[:40] in error


def test_the_question_cap_is_enforced(client, monkeypatch):
    """One careless loop would spend a 500-a-day budget in minutes."""
    monkeypatch.setattr(serve, "_ask", lambda *a: ("x", {}, 1.0))
    monkeypatch.setattr(serve, "MAX_QUESTIONS", 2)
    for _ in range(2):
        assert client.post("/ask", json={"question": "q"}).status_code == 200
    blocked = client.post("/ask", json={"question": "q"})
    assert blocked.status_code == 429


def test_one_visitor_cannot_spend_everybodys_day(client, monkeypatch):
    """The daily cap guards the key's bill; the per-visitor share keeps one
    person's loop from using up the page for everyone else."""
    monkeypatch.setattr(serve, "_ask", lambda *a: ("x", {}, 1.0))
    monkeypatch.setattr(serve, "PER_CLIENT_HOURLY", 2)
    for _ in range(2):
        assert client.post("/ask", json={"question": "q"}).status_code == 200
    blocked = client.post("/ask", json={"question": "q"})
    assert blocked.status_code == 429 and "per visitor" in blocked.json()["error"]
    assert serve._asked["count"] == 2, "a refused question was counted"


def test_the_forwarded_address_is_only_trusted_when_told_to(client, monkeypatch):
    """Behind no proxy, X-Forwarded-For is whatever the visitor typed."""
    monkeypatch.setattr(serve, "_ask", lambda *a: ("x", {}, 1.0))
    monkeypatch.setattr(serve, "PER_CLIENT_HOURLY", 1)
    first = client.post("/ask", json={"question": "q"}, headers={"x-forwarded-for": "1.1.1.1"})
    forged = client.post("/ask", json={"question": "q"}, headers={"x-forwarded-for": "2.2.2.2"})
    assert first.status_code == 200 and forged.status_code == 429
    monkeypatch.setattr(serve, "TRUST_PROXY", True)
    monkeypatch.setattr(serve, "_recent", {})
    for address in ("1.1.1.1", "2.2.2.2"):
        response = client.post("/ask", json={"question": "q"},
                               headers={"x-forwarded-for": f"9.9.9.9, {address}"})
        assert response.status_code == 200


def test_the_days_spend_survives_a_restart(client, monkeypatch, tmp_path):
    """Held only in memory, the count went back to zero on every restart, so a
    crash loop had no cap at all."""
    monkeypatch.setattr(serve, "_ask", lambda *a: ("x", {}, 1.0))
    monkeypatch.setattr(serve, "SPEND_FILE", str(tmp_path / "spend.json"))
    monkeypatch.setattr(serve, "_spend_day", {"day": None})
    monkeypatch.setattr(serve, "MAX_QUESTIONS", 3)
    for _ in range(3):
        assert client.post("/ask", json={"question": "q"}).status_code == 200
    # A restart: memory is gone, the file is not.
    monkeypatch.setattr(serve, "_asked", {"count": 0})
    monkeypatch.setattr(serve, "_spend_day", {"day": None})
    monkeypatch.setattr(serve, "_recent", {})
    assert client.post("/ask", json={"question": "q"}).status_code == 429


def test_a_new_day_starts_a_new_budget(client, monkeypatch):
    monkeypatch.setattr(serve, "_ask", lambda *a: ("x", {}, 1.0))
    monkeypatch.setattr(serve, "MAX_QUESTIONS", 1)
    assert client.post("/ask", json={"question": "q"}).status_code == 200
    assert client.post("/ask", json={"question": "q"}).status_code == 429
    monkeypatch.setattr(serve, "_today", lambda: "2999-01-01")
    assert client.post("/ask", json={"question": "q"}).status_code == 200


@pytest.mark.parametrize("secret", [
    "AIzaSyD" + "x" * 32, "AQ.Ex" + "y" * 40, "sk-ant-" + "z" * 40])
def test_no_error_ever_carries_a_key(client, monkeypatch, secret):
    """Errors reach whoever holds the link. A provider that echoes a request
    detail must never put the key on the page."""
    def boom(*a):
        raise OSError(f"401 bad key {secret}")

    monkeypatch.setattr(serve, "_ask", boom)
    error = client.post("/ask", json={"question": "q"}).json()["error"]
    assert secret not in error and "[redacted key]" in error
    reply = ("Error from Coordinator: Agent stopped due to exception "
             f"401 UNAUTHENTICATED {secret}")
    monkeypatch.setattr(serve, "_ask", lambda *a: (reply, {}, 1.0))
    error = client.post("/ask", json={"question": "q"}).json()["error"]
    assert secret not in error


def test_finished_measurements_do_not_accumulate_for_ever(monkeypatch):
    monkeypatch.setattr(serve, "MAX_KEPT_JOBS", 2)
    jobs = {f"j{i}": {"state": "done"} for i in range(5)}
    jobs["live"] = {"state": "running"}
    serve._prune_jobs(jobs)
    assert list(jobs) == ["j3", "j4", "live"]


def test_an_empty_question_costs_nothing(client, monkeypatch):
    called = []
    monkeypatch.setattr(serve, "_ask", lambda *a: called.append(1) or ("x", {}, 1.0))
    assert client.post("/ask", json={"question": "   "}).status_code == 400
    assert not called, "an empty question reached the provider"


def test_health_says_whether_it_is_serving_a_measured_champion(client):
    """A deployment with no state serves the baseline. Saying it is a measured
    winner would be the page's easiest lie."""
    body = client.get("/health").json()
    assert body["ok"] is True
    assert isinstance(body["measured"], bool)


def test_the_page_states_what_has_not_been_achieved(client):
    """The same admissions as the PDFs. A public page that quietly drops them
    is where an overstatement would actually reach somebody.

    The wording is derived from state, so this checks that a caveat is present
    and substantive rather than pinning a sentence that goes stale the moment
    the measurements change.
    """
    text = client.get("/").text
    assert "What it is not." in text
    caveat = serve.caveat()
    assert len(caveat) > 40, caveat
    assert caveat.rstrip().endswith("rather than left out.")
    assert "Stated in the repository" in text


def test_the_caveat_never_contradicts_the_champion(client):
    """The page states what it has not shown, derived from state.

    Written as prose in the template it went stale the moment an evolved
    candidate won: the page denied that any mutant had beaten the baselines
    directly beneath a header naming one as the best-measured topology.
    """
    body = client.get("/").text
    if serve.RECORD is not None and serve.RECORD.origin.startswith("mut:"):
        assert "no evolved candidate has beaten" not in body.lower()


def test_the_header_names_the_best_measurement_on_disk():
    """The header and the Measure tab's table are read from the same data, so
    they cannot disagree. They did: a committed state/champion.json that
    predated the twelfth measurement put +0.8453 under "best-measured" while
    the table beneath listed +0.8941."""
    from esp.eval import measurements

    best = measurements.best()
    _, _, record = serve.fitness_champion()
    if best is not None:
        assert record.fitness >= best.fitness


def test_the_caveat_quotes_the_model_control_the_replication_ran(client):
    """The caveat said the designer's shape had not been measured with its
    specialists promoted after the replication had measured exactly that, and
    it opened in lower case under "What it is not." Read from the summary now."""
    from esp.evolve import paid

    if serve.JUDGED is None:
        pytest.skip("not serving the held-out winner")
    control = paid.control()
    caveat = serve.caveat()
    assert "not measured" not in caveat
    assert caveat[0].isupper()
    assert (f"on {control.winner_better_on} questions against "
            f"{control.control_better_on}") in caveat
    assert f"p = {control.sign_test_p}" in caveat
    assert f"{100 * control.gain:.1f} points" in caveat


def test_without_the_replication_the_caveat_says_where_the_control_is(client, monkeypatch):
    if serve.JUDGED is None:
        pytest.skip("not serving the held-out winner")
    monkeypatch.setattr(serve, "CONTROL", None)
    caveat = serve.caveat()
    assert "results/replication/" in caveat
    assert caveat.rstrip().endswith("rather than left out.")


def test_the_caveat_does_not_present_an_old_figure_as_current(client):
    """The -0.333 was the surrogate at the first search, on nine samples. Said
    without that context it reads as the predictor's quality today."""
    caveat = serve.caveat()
    if "-0.333" in caveat or "\u22120.333" in caveat:
        assert "first used" in caveat


def test_the_caveat_reports_the_real_measurement_count(client):
    """A stated shortfall has to match what is actually on disk."""
    from esp.surrogate.predictor import MIN_SAMPLES

    measured = serve.measurement_count()
    body = client.get("/").text
    if measured < MIN_SAMPLES:
        assert f"there are {measured}" in body
        assert f"needs {MIN_SAMPLES} measurements" in body
    else:
        assert "has not trained" not in body


# ------------------------------------------- full answers, any provider

def test_a_long_explained_answer_reaches_the_visitor_whole(client, monkeypatch):
    """The page used to cut every answer at 2,000 characters -- exactly the
    explanation a person came to read."""
    long_answer = "The total penalty owed is 4500. " + "Evidence line. " * 400
    monkeypatch.setattr(serve, "_ask", lambda *a: (long_answer, {}, 1.0))
    body = client.post("/ask", json={"question": "anything"}).json()
    assert body["answer"] == long_answer


def test_the_page_offers_the_four_showcase_questions(client):
    import html

    from esp.serving import SHOWCASE, display_question

    text = client.get("/").text
    for task in SHOWCASE:
        # Escaped, as the page must: "depot's" arrives as "depot&#x27;s".
        assert html.escape(display_question(task)) in text
    assert "Answer with the number only" not in text


def test_a_showcase_question_as_displayed_is_graded(client, monkeypatch):
    from esp.serving import SHOWCASE, display_question

    task = SHOWCASE[3]
    explained = f"The total penalty owed is {task.answer}. It was worked out as follows."
    monkeypatch.setattr(serve, "_ask", lambda *a: (explained, {}, 1.0))
    body = client.post("/ask", json={"question": display_question(task)}).json()
    assert body["expected"] == task.answer
    assert body["correct"] is True


def test_the_answer_names_the_models_it_ran_on(client, monkeypatch):
    monkeypatch.setattr(serve, "_ask", lambda *a: ("x", {}, 1.0))
    body = client.post("/ask", json={"question": "q"}).json()
    assert body["provider"] == serve.SERVED.provider
    assert body["router_model"] and body["worker_model"]


def test_the_page_says_how_the_served_network_differs_from_the_measured_one(client):
    assert "reply format" in client.get("/").text or "not been measured" in client.get("/").text


def test_the_question_limit_message_is_not_about_one_providers_free_tier(client,
                                                                        monkeypatch):
    monkeypatch.setattr(serve, "MAX_QUESTIONS", 0)
    error = client.post("/ask", json={"question": "q"}).json()["error"]
    assert "free" not in error.lower() and "500 requests" not in error


def test_startup_asks_for_the_serving_providers_key_not_googles(monkeypatch, capsys):
    """A deployment holding only a Claude key refused to start at all."""
    from esp.serving import Served

    claude = serve.SERVED.genome.clone()
    claude.default_model = "claude-haiku-4-5"
    monkeypatch.setattr(serve, "SERVED", Served(claude, "anthropic", True))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", "AQ.EXAMPLE-not-a-real-key-0000000000000000000000")
    assert serve.main() == 1
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


# ------------------------------------------------------------ measuring

def _report(name_accuracy_tokens):
    from esp.eval.runner import TaskResult
    from esp.measure import Report

    accuracy, tokens = name_accuracy_tokens
    correct = round(accuracy * 4)
    results = [TaskResult(f"Q{i}", 1, i < correct, 1.0, "answer") for i in range(4)]
    return Report(network="n", suite="s", results=results, tokens=tokens, cost=0.0,
                  seconds=4.0, questions={r.task_id: "q" for r in results},
                  expected={r.task_id: "a" for r in results})


def _wait(client, job_id):
    import time
    for _ in range(100):
        state = client.get(f"/api/jobs/{job_id}").json()
        if state["state"] != "running":
            return state
        time.sleep(0.05)
    raise AssertionError("the measurement never finished")


@pytest.fixture
def measuring(monkeypatch):
    monkeypatch.setattr(serve, "_measured", {"count": 0})
    monkeypatch.setattr(serve, "SPEND_FILE", None)
    monkeypatch.setattr(serve, "MAX_MEASURE", 1000)
    return TestClient(serve.build_app())


def test_the_committed_networks_are_offered_with_what_they_scored(measuring):
    listed = measuring.get("/api/networks").json()
    committed = [n for n in listed if n["measured"]]
    assert len(committed) == 12
    assert all({"accuracy", "tokens", "agents", "on"} <= set(n["measured"]) for n in committed)


def test_job_poll_requires_configured_token_before_lookup(client, monkeypatch):
    monkeypatch.setattr(serve, "ACCESS_TOKEN", "test-token")
    path = "/api/jobs/unknown"
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get(path, headers={"Authorization": "Bearer test-token"}).status_code == 404


def test_measurement_retains_partial_report_on_daily_quota(measuring, monkeypatch):
    from esp.eval import runner

    network = measuring.get("/api/networks").json()[0]["id"]
    suite = "\n".join(json.dumps({"question": q, "answer": "7"})
                      for q in ("first", "quota", "queued"))
    measure = serve.measure_network
    monkeypatch.setattr(serve, "measure_network",
                        lambda *a, **kw: measure(*a, workers=1, **kw))
    monkeypatch.setattr(runner, "_ask", lambda _network, q: (
        "free-models-per-day exhausted" if q == "quota" else "7",
        {"total_tokens": 12}, 1.0,
    ))

    response = measuring.post("/api/measure", json={"networks": [network], "suite": suite})
    job = _wait(measuring, response.json()["job"])
    assert job["state"] == "error"
    assert job["done"] == 2
    report = job["reports"][0]
    assert report["status"] == "blocked"
    assert report["results"][0]["correct"] is True
    assert report["results"][2]["status"] == "unattempted"


def test_measurement_stops_after_openrouter_daily_quota(measuring, monkeypatch):
    from esp.eval.runner import DailyQuotaExhausted

    ids = [entry["id"] for entry in measuring.get("/api/networks").json()[:3]]
    calls = []

    def measure(*args, **kwargs):
        calls.append(args[0])
        if len(calls) == 1:
            return _report((1.0, 10))
        raise DailyQuotaExhausted("OpenRouter free-models-per-day quota exhausted")

    monkeypatch.setattr(serve, "measure_network", measure)
    response = measuring.post("/api/measure", json={"networks": ids})
    job = _wait(measuring, response.json()["job"])
    assert len(calls) == 2
    assert job["state"] == "error"
    assert job["reports"][0]["accuracy"] == 1.0
    assert [row["status"] for row in job["reports"][1:]] == ["blocked", "unattempted"]


@pytest.mark.parametrize("body,complaint", [
    ({"networks": []}, "at least one"),
    ({"networks": ["a", "b", "c", "d", "e"]}, "at most"),
    ({"networks": ["no-such-network"]}, "unknown"),
    ({"networks": ["__first__"], "suite": "{nope"}, "not JSON"),
    ({"networks": ["__first__"], "suite": "\n".join(
        f'{{"question": "q{i}", "answer": "a"}}' for i in range(60))}, "at most 50"),
    ({"networks": ["__first__"], "suite": json.dumps(
        {"question": "q" * 1_001, "answer": "a"})}, "longer than 1,000"),
])
def test_a_bad_measurement_request_is_refused_before_anything_runs(measuring, body, complaint):
    if body["networks"] == ["__first__"]:
        body = {**body, "networks": [measuring.get("/api/networks").json()[0]["id"]]}
    response = measuring.post("/api/measure", json=body)
    assert response.status_code == 400 and complaint in response.json()["error"]
    assert serve._measured["count"] == 0, "a refused request spent budget"



def test_a_measurement_never_shows_a_key(measuring, monkeypatch):
    """A job's reports carry the networks' replies and the providers' errors as
    they came back. A key in either must not reach whoever holds the link."""
    secret = "sk-ant-" + "z" * 40
    listed = measuring.get("/api/networks").json()
    first, second = listed[0]["id"], listed[1]["id"]

    def fake_measure(hocon, tasks, suite, on_result):
        if hocon == serve.candidates()[second].hocon:
            raise OSError(f"401 bad key {secret}")
        report = _report((0.75, 1000))
        report.results[0].answer = f"the provider said {secret}"
        return report

    monkeypatch.setattr(serve, "measure_network", fake_measure)
    job = measuring.post("/api/measure", json={"networks": [first, second]}).json()["job"]
    state = _wait(measuring, job)
    assert secret not in json.dumps(state)
    assert "[redacted key]" in json.dumps(state)


def test_the_deployment_budget_is_enforced_up_front(measuring, monkeypatch):
    monkeypatch.setattr(serve, "MAX_MEASURE", 10)
    first = measuring.get("/api/networks").json()[0]["id"]
    response = measuring.post("/api/measure", json={"networks": [first]})   # 17 runs
    assert response.status_code == 429 and "left of its 10" in response.json()["error"]


def test_a_measurement_runs_reports_every_network_and_marks_the_front(measuring, monkeypatch):
    listed = measuring.get("/api/networks").json()
    a, b, c = listed[0], listed[1], listed[2]
    # Keyed by id: two committed networks share the name mut:reassign_model.
    outcomes = {a["id"]: (0.75, 1000), b["id"]: (0.5, 2000)}

    def fake_measure(hocon, tasks, suite, on_result):
        name = next(n["id"] for n in listed if serve.candidates()[n["id"]].hocon == hocon)
        if name not in outcomes:
            raise OSError("the whole evaluation cost zero tokens")
        report = _report(outcomes[name])
        for result in report.results:
            on_result(result)
        return report

    monkeypatch.setattr(serve, "measure_network", fake_measure)
    started = measuring.post("/api/measure", json={
        "networks": [a["id"], b["id"], c["id"]],
        "suite": '{"question": "q", "answer": "a"}'})
    assert started.status_code == 200, started.text
    done = _wait(measuring, started.json()["job"])

    assert done["state"] == "done"
    rows = {r["id"]: r for r in done["reports"]}
    assert rows[a["id"]]["pareto"] and not rows[b["id"]]["pareto"], (
        "the better-and-cheaper network is on the front; the other is dominated")
    assert "zero tokens" in rows[c["id"]]["error"], "one failure must not stop the others"


def test_only_one_measurement_runs_at_a_time(measuring, monkeypatch):
    monkeypatch.setattr(serve, "run_job", lambda *args: None)
    first = measuring.get("/api/networks").json()[0]["id"]
    assert measuring.post("/api/measure", json={"networks": [first]}).status_code == 200
    assert measuring.post("/api/measure", json={"networks": [first]}).status_code == 409


def test_the_page_lists_every_benchmark_question_not_four(client):
    import html

    from esp.eval.tasks import TASKS
    from esp.serving import display_question

    text = client.get("/").text
    assert all(html.escape(display_question(t)) in text for t in TASKS)
    assert "Measure networks" in text


def test_the_pages_script_parses(client):
    """A newline escape once turned into a real line break inside a string and
    left the Measure tab dead in every browser. Parsed here, not assumed."""
    import shutil
    import subprocess

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = client.get("/").text.split("<script>")[1].split("</script>")[0]
    done = subprocess.run([node, "-e", "new Function(require('fs').readFileSync(0,'utf8'))"],
                          input=script, capture_output=True, text=True, encoding="utf-8",
                          timeout=30)
    assert done.returncode == 0, done.stderr


def test_an_explained_answer_is_formatted_and_markup_stays_text(client):
    """The front man explains in markdown, and the page showed the asterisks and
    backticks as written. The page's own `el` and `rich` run here against a
    minimal DOM: bold, code and headings become elements, and a reply carrying
    markup is still only text."""
    import re
    import shutil
    import subprocess

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = client.get("/").text.split("<script>")[1].split("</script>")[0]
    assert ".innerHTML" not in script
    functions = (re.search(r"^function el\(.*?return e}", script, re.M | re.S).group(0) + "\n"
                 + re.search(r"^function rich\(.*?^}", script, re.M | re.S).group(0))
    harness = """
class Text { constructor(t) { this.text = String(t); } get textContent() { return this.text; } }
class Node {
  constructor(tag) { this.tag = tag; this.children = []; }
  set textContent(t) { this.children = t === '' ? [] : [new Text(t)]; }
  get textContent() { return this.children.map(c => c.textContent).join(''); }
  appendChild(c) { this.children.push(c); return c; }
}
const document = { createElement: t => new Node(t), createTextNode: t => new Text(t) };
""" + functions + """
const root = new Node('div');
rich(root, process.argv[1]);
console.log(JSON.stringify({text: root.textContent,
  parts: root.children.map(c => [c.tag || 'text', c.textContent])}));
"""
    reply = ("There were **3 incidents**, in `incident-INC-4425.txt`.\n"
             "## How\n<img src=x onerror=alert(1)>")
    done = subprocess.run([node, "-e", harness, reply], capture_output=True, text=True,
                          timeout=30)
    assert done.returncode == 0, done.stderr
    shown = json.loads(done.stdout)
    assert shown["text"] == ("There were 3 incidents, in incident-INC-4425.txt.\n"
                             "How\n<img src=x onerror=alert(1)>")
    assert ["b", "3 incidents"] in shown["parts"]
    assert ["code", "incident-INC-4425.txt"] in shown["parts"]
    assert ["b", "How"] in shown["parts"]
    assert ["text", "<img src=x onerror=alert(1)>"] in shown["parts"]


def test_a_busy_router_falls_back_and_says_so(client, monkeypatch):
    """The champion's router runs on a model the free tier allows about twenty
    requests a day, and on the first live run it answered 503 "high demand" to
    three of four questions. The page retries once with every agent on the
    workers' model, and labels the answer as coming from an unmeasured variant."""
    if serve.FALLBACK_HOCON is None:
        pytest.skip("the served champion promotes no agent")
    busy = ("Error from Coordinator: Agent stopped due to exception 503 UNAVAILABLE. "
            "This model is currently experiencing high demand.")
    calls = []

    def ask(hocon, question):
        calls.append(hocon)
        return (busy, {}, 1.0) if hocon == serve.HOCON else ("J. Vasquez", {}, 2.0)

    monkeypatch.setattr(serve, "_ask", ask)
    body = client.post("/ask", json={"question": "who manages D08?"}).json()
    assert calls == [serve.HOCON, serve.FALLBACK_HOCON]
    assert body["answer"] == "J. Vasquez"
    assert "has not been measured" in body["fallback"]
    assert body["router_model"] == body["worker_model"]


def test_a_refused_key_is_not_retried(client, monkeypatch):
    """Only an unavailable model is worth a second paid attempt. A bad key
    fails the same way on every model."""
    calls = []
    refused = ("Error from Coordinator: Agent stopped due to exception 401 "
               "UNAUTHENTICATED API key not valid")
    monkeypatch.setattr(serve, "_ask", lambda *a: calls.append(1) or (refused, {}, 1.0))
    assert client.post("/ask", json={"question": "q"}).status_code == 502
    assert len(calls) == 1


def test_an_answer_from_the_measured_network_claims_no_fallback(client, monkeypatch):
    monkeypatch.setattr(serve, "_ask", lambda *a: ("J. Vasquez", {}, 1.0))
    assert client.post("/ask", json={"question": "q"}).json()["fallback"] is None


def test_idle_visitors_are_forgotten(client, monkeypatch):
    """The per-visitor table must not grow by one entry per address for as
    long as a public page runs."""
    from collections import deque
    monkeypatch.setattr(serve, "MAX_TRACKED_CLIENTS", 2)
    old = serve.time.monotonic() - 7200
    monkeypatch.setattr(serve, "_recent", {f"10.0.0.{i}": deque([old]) for i in range(5)})
    serve._over_client_limit("10.9.9.9")
    assert list(serve._recent) == ["10.9.9.9"]


def test_a_failure_is_logged_whole_for_the_operator(client, monkeypatch, capsys):
    """The visitor gets one redacted line; the server log gets the stack."""
    secret = "AIzaSyD" + "q" * 32

    def boom(*a):
        raise OSError(f"deep failure {secret}")

    monkeypatch.setattr(serve, "_ask", boom)
    client.post("/ask", json={"question": "q"})
    logged = capsys.readouterr().err
    assert "Traceback" in logged and "deep failure" in logged
    assert secret not in logged



def test_a_body_over_the_cap_is_refused_before_it_is_read(client, monkeypatch):
    """The schema's limits apply after a body is read and parsed whole: a 150 MB
    question was read, parsed and echoed back."""
    called = []
    monkeypatch.setattr(serve, "_ask", lambda *a: called.append(1) or ("x", {}, 1.0))
    big = json.dumps({"question": "q" * (serve.MAX_BODY_BYTES + 1)})
    response = client.post("/ask", content=big, headers={"content-type": "application/json"})
    assert response.status_code == 413 and not called
    chunked = client.post("/ask", content=iter([b'{"question": "q"}']),
                          headers={"content-type": "application/json"})
    assert chunked.status_code == 411 and not called



def test_an_over_long_question_is_refused_not_cut(client, monkeypatch):
    """Questions of 1,001 to 4,000 characters were accepted and silently cut."""
    called = []
    monkeypatch.setattr(serve, "_ask", lambda *a: called.append(a) or ("x", {}, 1.0))
    response = client.post("/ask", json={"question": "q" * (serve.MAX_QUESTION_CHARS + 1)})
    assert response.status_code == 422 and not called


def test_a_malformed_request_is_not_echoed_back(client):
    """FastAPI's own 422 returned every input in full."""
    secret = "sk-ant-" + "z" * 40
    response = client.post("/ask", json={"question": secret * 200})
    assert response.status_code == 422
    assert secret not in response.text and "question" in response.json()["error"]


def test_the_page_cannot_be_framed_by_another_site_and_has_no_api_docs(client):
    """It has paid buttons, so another site must not frame it and click them;
    huggingface.co may, because Spaces shows the app in an iframe there."""
    policy = client.get("/").headers["content-security-policy"]
    assert policy.startswith("frame-ancestors") and "https://huggingface.co" in policy
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_a_failure_shown_to_a_visitor_hides_server_paths(client, monkeypatch):
    def boom(*a):
        raise FileNotFoundError(2, "No such file or directory", "/app/.esp-networks/abc.hocon")

    monkeypatch.setattr(serve, "_ask", boom)
    error = client.post("/ask", json={"question": "q"}).json()["error"]
    assert "/app/.esp-networks" not in error and "[path]" in error


def test_the_server_never_takes_the_client_address_from_a_header(monkeypatch, tmp_path):
    """uvicorn trusts X-Forwarded-For from 127.0.0.1 by default, so behind a
    local proxy every visitor chose their own address and hourly share."""
    import uvicorn

    seen = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: seen.update(options))
    monkeypatch.setattr(serve.corpus_tool, "MAX_RESULTS", serve.corpus_tool.MAX_RESULTS)
    monkeypatch.setattr(serve, "key_problem", lambda *a: None)
    monkeypatch.setattr(serve, "SPEND_FILE", None)
    monkeypatch.setenv("ESP_STATE", str(tmp_path))
    monkeypatch.setenv(serve.key_name_for(serve.SERVED.genome.default_model), "set")
    assert serve.main() == 0
    assert seen["proxy_headers"] is False


def test_server_keeps_budget_and_jobs_in_one_worker(monkeypatch):
    monkeypatch.setenv("ESP_WEB_HOST", "127.0.0.1")
    import uvicorn

    seen = {}
    monkeypatch.setenv("WEB_CONCURRENCY", "4")
    monkeypatch.setenv("ESP_WEB_REPLAY_ONLY", "1")
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: seen.update(options))
    assert serve.main() == 0
    assert seen["workers"] == 1
    assert seen["host"] == "127.0.0.1"


def test_an_oversized_body_is_refused_before_it_is_read(client, monkeypatch):
    called = []
    monkeypatch.setattr(serve, "_ask", lambda *a: called.append(1) or ("x", {}, 1.0))
    response = client.post("/ask", json={"question": "q" * 10_000})
    assert response.status_code == 422 and not called


# ------------------------------------------- the network it serves

def test_the_page_serves_the_held_out_winner_by_default():
    """The page used to serve the best network on the seventeen it was chosen
    on, which tied the designer on held-out questions at 2.1 times the cost."""
    from esp.evolve import paid

    if serve.SERVE != "heldout":
        pytest.skip("ESP_SERVE is set to something else here")
    assert serve.NAME == paid.WINNER_NAME
    assert serve.GENOME.genome_hash() == paid.WINNER_HASH


def test_the_header_quotes_the_held_out_result_and_the_caveat_its_cost(client):
    if serve.JUDGED is None:
        pytest.skip("not serving the held-out winner")
    text = client.get("/").text
    assert "94.5% correct against 84.0%" in text
    assert "94% more per question" in serve.caveat()
    assert client.get("/health").json()["judged_held_out"] is True


def test_the_width_is_set_when_the_server_starts_and_not_on_import(monkeypatch):
    """Importing the page must not change the search for the rest of the
    process; starting it must serve the width the winner was judged at."""
    from esp.eval import corpus_tool
    from esp.evolve import paid

    if serve.JUDGED is None:
        pytest.skip("not serving the held-out winner")
    monkeypatch.delenv("ESP_SEARCH_RESULTS", raising=False)
    monkeypatch.setattr(corpus_tool, "MAX_RESULTS", 3)
    assert serve.serve_at_judged_width() == paid.WINNER_SEARCH_RESULTS
    monkeypatch.setattr(corpus_tool, "MAX_RESULTS", 3)
    monkeypatch.setenv("ESP_SEARCH_RESULTS", "3")
    assert serve.serve_at_judged_width() == 3


def test_the_answer_names_every_agents_model(client, monkeypatch):
    """The promoted agent is not always the router: the winner promotes its
    Researcher, and "router X, workers Y" named the wrong one."""
    monkeypatch.setattr(serve, "_ask", lambda *a: ("x", {}, 1.0))
    models = client.post("/ask", json={"question": "q"}).json()["models"]
    expected = {name: agent.model or serve.SERVED.genome.default_model
                for name, agent in serve.SERVED.genome.agents.items()
                if name in serve.SERVED.genome.reachable()}
    assert models == expected


def test_the_fallback_retry_is_charged_to_the_days_cap(client, monkeypatch):
    """The retry is a second paid run of the network. Uncounted, a page whose
    router was busy all day spent twice its cap."""
    if serve.FALLBACK_HOCON is None:
        pytest.skip("the served champion promotes no agent")
    busy = "Error: Agent stopped due to exception 503 UNAVAILABLE"
    monkeypatch.setattr(serve, "_ask", lambda hocon, q: (busy, {}, 1.0) if hocon == serve.HOCON
                        else ("J. Vasquez", {}, 1.0))
    assert client.post("/ask", json={"question": "who manages D08?"}).status_code == 200
    assert serve._asked["count"] == 2

    calls = []
    monkeypatch.setattr(serve, "_ask", lambda hocon, q: calls.append(hocon) or (busy, {}, 1.0))
    monkeypatch.setattr(serve, "_asked", {"count": serve.MAX_QUESTIONS - 1})
    assert client.post("/ask", json={"question": "who manages D08?"}).status_code == 502
    assert calls == [serve.HOCON], "the retry ran with no budget left for it"


@pytest.mark.parametrize("saved", [
    {"day": "TODAY", "asked": None, "measured": "many"},
    [1, 2, 3],
    "a string",
])
def test_damaged_spend_file_blocks_paid_work(client, monkeypatch, tmp_path, saved):
    path = tmp_path / "spend.json"
    if isinstance(saved, dict):
        saved = {**saved, "day": serve._today()}
    path.write_text(json.dumps(saved), encoding="utf-8")
    monkeypatch.setattr(serve, "SPEND_FILE", str(path))
    monkeypatch.setattr(serve, "_spend_day", {"day": None})
    before = path.read_bytes()
    monkeypatch.setattr(serve, "_ask", lambda *a: pytest.fail("unexpected spend"))
    assert client.get("/ready").status_code == 503
    assert client.get("/health").status_code == 200
    assert client.post("/ask", json={"question": "who manages D08?"}).status_code == 503
    assert not serve._charge_retry()
    assert path.read_bytes() == before


def test_an_ipv6_visitor_shares_one_hourly_allowance_across_their_slash_64():
    """Keyed on the full address, changing the low 64 bits bought a fresh share."""
    assert serve._bucket("2001:db8:1:2::1") == serve._bucket("2001:db8:1:2:ffff::9")
    assert serve._bucket("2001:db8:1:2::1") != serve._bucket("2001:db8:1:3::1")
    assert serve._bucket("203.0.113.7") == "203.0.113.7"
    assert serve._bucket("::ffff:203.0.113.7") == "203.0.113.7"
    assert serve._bucket("testclient") == "testclient"


def test_an_agent_failure_shown_to_a_visitor_hides_server_paths(client, monkeypatch):
    reply = ("Agent stopped due to exception: FileNotFoundError "
             "/app/.esp-networks/abc123.hocon")
    monkeypatch.setattr(serve, "_ask", lambda *a: (reply, {}, 1.0))
    body = client.post("/ask", json={"question": "who manages D08?"}).json()
    assert "/app/.esp-networks" not in body["error"]


def test_a_token_deployment_refuses_a_paid_request_without_it(client, monkeypatch):
    """ESP_WEB_TOKEN makes a deployment private. A question without the token
    must be refused before anything is spent, and the page itself stays free."""
    monkeypatch.setattr(serve, "ACCESS_TOKEN", "s3cret-token")
    monkeypatch.setattr(serve, "_ask", lambda *a: pytest.fail("spent without a token"))
    assert client.post("/ask", json={"question": "who manages D08?"}).status_code == 401
    wrong = {"Authorization": "Bearer guess"}
    assert client.post("/ask", json={"question": "x"}, headers=wrong).status_code == 401
    assert client.get("/").status_code == 200
    assert serve._asked["count"] == 0


def test_the_right_token_is_let_through(client, monkeypatch):
    monkeypatch.setattr(serve, "ACCESS_TOKEN", "s3cret-token")
    monkeypatch.setattr(serve, "_ask", lambda *a: ("J. Vasquez", {}, 1.0))
    response = client.post("/ask", json={"question": "who manages D08?"},
                           headers={"Authorization": "Bearer s3cret-token"})
    assert response.status_code == 200, response.text


def test_every_response_carries_a_request_id_that_is_logged(client, caplog):
    """A visitor reporting a failure can quote the id, and the operator can find
    the line. A caller's id is kept only when it is plain."""
    with caplog.at_level("INFO", logger="esp.web"):
        response = client.get("/health", headers={"X-Request-ID": "visitor-42"})
        odd = client.get("/health", headers={"X-Request-ID": "bad id\nforged line"})
    assert response.headers["X-Request-ID"] == "visitor-42"
    assert odd.headers["X-Request-ID"] != "bad id\nforged line"
    assert any("id=visitor-42" in r.getMessage() and "/health 200" in r.getMessage()
               for r in caplog.records)


def test_durable_job_history(measuring, tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    monkeypatch.setenv("ESP_STATE", str(tmp_path))
    monkeypatch.setattr(serve, "MAX_KEPT_JOBS", 2)
    monkeypatch.setattr(serve, "ACCESS_TOKEN", "secret-for-history")
    auth = {"Authorization": "Bearer secret-for-history"}
    network = next(iter(serve.candidates()))

    def measure(*args, on_result, **kwargs):
        on_result(None)
        report = _report((0.75, 1000))
        report.questions["Q0"] = "secret-for-history"
        return report

    monkeypatch.setattr(serve, "measure_network", measure)
    client = TestClient(serve.build_app(), headers=auth)
    ids = []
    for _ in range(3):
        job = client.post("/api/measure", json={"networks": [network]}).json()["job"]
        ids.append(job)
        latest = _wait(client, job)
        assert latest["state"] == "done"
    restored = TestClient(serve.build_app())
    path = f"/api/jobs/{job}"
    assert restored.get(path).status_code == 401
    assert restored.get(f"/api/jobs/{ids[0]}", headers=auth).status_code == 404
    assert restored.get(f"/api/jobs/{ids[1]}", headers=auth).status_code == 200
    with ThreadPoolExecutor(5) as readers:
        for response in readers.map(lambda _: restored.get(path, headers=auth), range(10)):
            assert response.json() == latest
            assert "secret-for-history" not in response.text
    assert b"secret-for-history" not in (tmp_path / "jobs.sqlite3").read_bytes()


def test_interrupted_job_is_never_retried(measuring, tmp_path, monkeypatch):
    monkeypatch.setenv("ESP_STATE", str(tmp_path))
    monkeypatch.setattr(serve, "run_job", lambda *args: None)
    client = TestClient(serve.build_app())
    payload = {"networks": [next(iter(serve.candidates()))]}
    job = client.post("/api/measure", json=payload).json()["job"]
    assert client.post("/api/measure", json=payload).status_code == 409
    restored = TestClient(serve.build_app())
    row = restored.get(f"/api/jobs/{job}").json()
    assert row["state"] == "error" and "interrupt" in row["error"].lower()
    assert row["current"] is None and row["done"] == 0


def test_history_failure_blocks_spend(measuring, tmp_path, monkeypatch):
    invalid = tmp_path / "file"
    invalid.touch()
    monkeypatch.setenv("ESP_STATE", str(invalid))
    called = []
    monkeypatch.setattr(serve, "run_job", lambda *args: called.append(1))
    client = TestClient(serve.build_app())
    payload = {"networks": [next(iter(serve.candidates()))]}
    assert client.post("/api/measure", json=payload).status_code == 503
    assert client.get("/api/jobs/unknown").status_code == 503
    assert not called and not serve._measured["count"]


def test_restricted_modes_skip_history(tmp_path, monkeypatch):
    monkeypatch.setenv("ESP_STATE", str(tmp_path))
    monkeypatch.setattr(serve, "ACCESS_TOKEN", "demo")
    serve.build_app(replay_only=True)
    serve.build_app(reviewer_keys=True)
    assert not list(tmp_path.iterdir())


def test_unwritable_spend_ledger_blocks_measurement(measuring, tmp_path, monkeypatch):
    monkeypatch.setattr(serve, "SPEND_FILE", str(tmp_path))
    monkeypatch.setenv("ESP_STATE", str(tmp_path))
    called = []
    monkeypatch.setattr(serve, "run_job", lambda *args: called.append(1))
    client = TestClient(serve.build_app())
    payload = {"networks": [next(iter(serve.candidates()))]}
    assert client.post("/api/measure", json=payload).status_code == 503
    assert not called and not serve._measured["count"]


def test_playground_rejects_explicit_negation(client, monkeypatch):
    task = serve.TASKS[0]
    monkeypatch.setattr(serve, "_ask", lambda *a: (f"not {task.answer}", {}, 0.1))
    result = client.post("/ask", json={"question": task.question})
    assert result.json()["correct"] is False


def test_recovered_partial_report_survives_second_restart(tmp_path):
    from esp.service.jobs import JobHistory

    history = JobHistory(tmp_path, 2)
    assert history.recover() == {}
    partial = {"id": "a", "state": "running", "done": 2, "current": "network",
               "reports": [{"accuracy": 0.5}], "total": 4}
    history.save(partial)
    recovered = history.recover()["a"]
    assert recovered["reports"] == partial["reports"]
    assert recovered["state"] == "error" and recovered["done"] == 2
    assert history.recover()["a"] == recovered


def test_report_bookmark_only_reads_existing_job(client):
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = client.get("/").text.split("<script>")[1].split("</script>")[0]
    harness = """
const id = 'a'.repeat(32), location = {hash:'#job='+id};
const elements = {};
global.document = {
  getElementById: key => elements[key] ??= {setAttribute(){}},
  querySelector: () => ({value:'builtin'})
};
const paths = [];
async function fetch(path, options) {
  if (options.method) throw new Error('no writes allowed');
  paths.push(path);
  return {ok:true, text:async () => JSON.stringify(path==='/api/networks' ? [] :
    {state:'error',error:'interrupted',reports:[],done:1,total:4})};
}
setImmediate(() => {
  const assert = require('node:assert/strict');
  assert.deepEqual(paths.sort(), ['/api/jobs/'+id, '/api/networks']);
  assert.equal(elements.mstatus.textContent, 'Stopped: interrupted');
  assert.equal(elements.run.disabled, true);
});
"""
    result = subprocess.run([node, "-"], input=harness + script, capture_output=True,
                            encoding="utf-8", timeout=20, check=False)
    assert result.returncode == 0, result.stderr


def test_sanitized_ask_success(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-local-provider-credential")
    monkeypatch.setattr(serve, "_ask", lambda *a: ("fake-local-provider-credential", {}, 1))
    response = client.post("/ask", json={"question": "what?"})
    assert response.status_code == 200
    assert "fake-local-provider-credential" not in response.text


def test_broken_history_stops_readiness_and_new_jobs(tmp_path, monkeypatch):
    monkeypatch.setenv("ESP_STATE", str(tmp_path))
    monkeypatch.setattr(serve, "MAX_MEASURE", 1000)
    called = []
    monkeypatch.setattr(serve, "run_job", lambda *args: called.append(1))
    client = TestClient(serve.build_app())
    assert client.get("/ready").status_code == 200
    (tmp_path / "jobs.sqlite3").write_bytes(b"database is corrupt")
    payload = {"networks": [next(iter(serve.candidates()))]}
    assert client.post("/api/measure", json=payload).status_code == 503
    assert client.get("/ready").status_code == 503
    assert client.get("/health").status_code == 200
    assert not called


def test_corrupt_job_data_is_not_returned(tmp_path, monkeypatch):
    import sqlite3
    from contextlib import closing

    from esp.service.jobs import JobHistory

    monkeypatch.setenv("ESP_STATE", str(tmp_path))
    db = JobHistory(tmp_path, 10)
    db.recover()
    with closing(sqlite3.connect(db.path)) as connection, connection:
        connection.execute("INSERT INTO jobs VALUES ('job', 'done', '[]')")
    client = TestClient(serve.build_app())
    assert client.get("/api/jobs/job").status_code == 503


def test_replay_compares_the_same_trials_and_never_invents_missing_answers():
    source = serve.recorded_comparison()
    assert source.count('data-trial="') == 200
    assert source.count('class="missing"') == 12
    assert source.count('class="correct"') == 151 + 187
    assert source.count('class="wrong"') == (188 - 151) + (200 - 187)
    assert source.count('data-trial="J100-1"') == 1
    assert 'id="differences"' in source
    assert "71/80" in source and "60/80" in source
    assert "<script" not in source and "https://" not in source


def test_cli_defaults_to_private_loopback(monkeypatch):
    import uvicorn

    monkeypatch.delenv("ESP_WEB_HOST", raising=False)
    monkeypatch.setenv("ESP_WEB_REPLAY_ONLY", "1")
    seen = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: seen.update(options))
    assert serve.main() == 0
    assert seen["host"] == "127.0.0.1"


@pytest.mark.parametrize("content", ["{", "{}", '{"day": "2026-01-01", "asked": -2}'])
def test_unreadable_ledger_prevents_measurement(measuring, tmp_path, monkeypatch, content):
    path = tmp_path / "spend.json"
    path.write_text(content)
    monkeypatch.setattr(serve, "SPEND_FILE", str(path))
    monkeypatch.setattr(serve, "run_job", lambda *a: pytest.fail("unexpected work"))
    payload = {"networks": [next(iter(serve.candidates()))]}
    assert measuring.post("/api/measure", json=payload).status_code == 503
    assert path.read_text() == content


def test_missing_initialized_ledger_blocks_spend(client, monkeypatch, tmp_path):
    path = tmp_path / "daily.json"
    monkeypatch.setattr(serve, "SPEND_FILE", str(path))
    monkeypatch.setattr(serve, "_ask", lambda *a: ("x", {}, 1.0))
    assert client.post("/ask", json={"question": "q"}).status_code == 200
    path.unlink()
    assert client.post("/ask", json={"question": "q"}).status_code == 503


def test_attempt_budget_gates_spending_and_readiness(client, monkeypatch, tmp_path):
    from esp.service import attempt_budget

    monkeypatch.setenv("ESP_ATTEMPT_DB", str(tmp_path / "budget.db"))
    monkeypatch.setattr(serve, "_ask", lambda *a: pytest.fail("unexpected dispatch"))
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 503
    assert client.post("/ask", json={"question": "hello"}).status_code == 503
    attempt_budget.initialize(0)
    assert client.post("/ask", json={"question": "hello"}).status_code == 429
    assert client.post("/api/measure", json={"networks": ["designer"]}).status_code == 429
    assert serve._asked["count"] == 0
    attempt_budget.set_limit(1)
    assert client.get("/ready").status_code == 200


def test_network_facing_operator_requires_budget_and_auth(monkeypatch, tmp_path):
    import uvicorn

    from esp.service import attempt_budget

    monkeypatch.setenv("ESP_WEB_HOST", "0.0.0.0")
    monkeypatch.setattr(serve, "key_problem", lambda *a: None)
    monkeypatch.setattr(serve, "ACCESS_TOKEN", "")
    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: pytest.fail("unsafe startup"))
    monkeypatch.delenv(attempt_budget.ENV, raising=False)
    assert serve.main() == 1
    monkeypatch.setattr(serve, "ACCESS_TOKEN", "fake")
    assert serve.main() == 1
    monkeypatch.setenv(attempt_budget.ENV, str(tmp_path / "missing.db"))
    assert serve.main() == 1
