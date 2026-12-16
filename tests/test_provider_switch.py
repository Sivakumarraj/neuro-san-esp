"""Running on a different provider must be configuration, not a rewrite.

neuro-san ships policies for both Google and OpenRouter and resolves the client
class from the model name, so the framework was never the obstacle -- this
repository was. The provider key name, the model tiers and the network default
were all baked into Python, which meant the project could only ever be run
against one account.

`openrouter/free` matters specifically: it is OpenRouter's own free router,
which picks an available free model per request and moves off exhausted ones
itself. That is the same job `esp/eval/failover.py` does by hand for Google.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from esp.config import key_name_for, llm_config
from esp.eval.failover import models_named

# asyncio on Windows requires SystemRoot even in an isolated subprocess.
_PROCESS_ENV = {k: os.environ[k] for k in
                ("PATH", "SystemRoot", "TEMP", "TMP", "PYTHONPYCACHEPREFIX", "PYTHONUTF8")
                if k in os.environ}
ROOT = Path(__file__).resolve().parent.parent


def test_named_openrouter_model_keeps_openrouter_auth_and_uses_catalog_slug():
    model = "openrouter/openai/gpt-5.4-nano"
    assert key_name_for(model) == "OPENROUTER_API_KEY"
    assert llm_config(model) == {"class": "openrouter", "model_name": "openai/gpt-5.4-nano"}

# The quota metric in a real Google 429 is a URL path, and it is the reason the
# model parser cannot simply look for "something/something".
REAL_GOOGLE_429 = (
    "429 RESOURCE_EXHAUSTED quotaId GenerateRequestsPerDayPerProjectPerModel "
    "quota_metric generativelanguage.googleapis.com/"
    "generate_content_free_tier_requests model gemini-3.1-flash-lite limit 500")


# ------------------------------------------------- reading a 429 from either

def test_a_google_model_is_still_read_out_of_a_real_payload():
    assert models_named(REAL_GOOGLE_429) == ["gemini-3.1-flash-lite"]


def test_a_quota_metric_url_is_not_mistaken_for_a_model():
    """Widening the pattern for `vendor/model` matched the metric path first,
    so the service would have retired `com/generate_content_free_tier_requests`
    and left the model that actually ran out on the ladder."""
    assert not [m for m in models_named(REAL_GOOGLE_429) if "/" in m]


@pytest.mark.parametrize("text,expected", [
    ("429 for openrouter/free", "openrouter/free"),
    ("rate limited: meta-llama/llama-3.3-70b-instruct:free",
     "meta-llama/llama-3.3-70b-instruct:free"),
    ("upstream 429 from mistralai/mistral-7b-instruct",
     "mistralai/mistral-7b-instruct"),
])
def test_an_openrouter_model_is_read_out_of_a_429(text, expected):
    """Without this the service records nothing, and the next wake spends real
    calls rediscovering the exhaustion it already found."""
    assert expected in models_named(text)


# --------------------------------------------------------- provider keys

# Key-shaped, because `provider_keys` now asks whether the value could be a key
# rather than only whether it is non-empty. "x" satisfied a presence check and
# is exactly the kind of value the preflight has to reject.
FAKE_GOOGLE = "AQ.EXAMPLE-not-a-real-key-0000000000000000000000000000"
FAKE_OPENROUTER = "sk-or-v1-" + "0" * 56


def test_either_provider_key_satisfies_the_preflight(monkeypatch):
    from esp.config import provider_keys

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_OPENROUTER)
    assert provider_keys() == ["OPENROUTER_API_KEY"]

    monkeypatch.setenv("GOOGLE_API_KEY", FAKE_GOOGLE)
    assert set(provider_keys()) == {"GOOGLE_API_KEY", "OPENROUTER_API_KEY"}


def test_no_key_at_all_is_still_a_refusal(monkeypatch):
    from esp.config import provider_keys

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert provider_keys() == []


def test_the_preflight_names_which_key_it_found(monkeypatch):
    """"A key is set" is useless to somebody debugging why the key they pasted
    is not the one being used."""
    from esp.config import key_source

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", FAKE_OPENROUTER)
    assert "OPENROUTER_API_KEY" in key_source()


# ------------------------------------------------- the model reaches the wire

def render(env: dict[str, str]) -> str:
    """A subprocess, because the model names are read at import."""
    code = ("from esp.genome.seeds import designer_shaped;"
            "g=designer_shaped();print(g.genome_hash());print(g.to_hocon())")
    finished = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, text=True, capture_output=True,
        env={**_PROCESS_ENV, "PYTHONPATH": str(ROOT), **env})
    assert finished.returncode == 0, finished.stderr
    return finished.stdout


def test_the_configured_model_is_what_the_network_asks_for():
    out = render({"ESP_DEFAULT_MODEL": "openrouter/free",
                  "ESP_MODEL_TIERS": "openrouter/free"})
    assert '"model_name": "openrouter/free"' in out
    assert "gemini" not in out


def test_changing_the_model_changes_the_genome_hash():
    """The model is part of the genome, so the cache must miss. A fitness
    measured on Gemini does not describe a network running on Llama, and a
    cache that quietly returned the old number would say it did."""
    google = render({}).splitlines()[0]
    openrouter = render({"ESP_DEFAULT_MODEL": "openrouter/free",
                         "ESP_MODEL_TIERS": "openrouter/free"}).splitlines()[0]
    assert google != openrouter


def test_the_openrouter_driver_is_declared_not_lazily_installed():
    """neuro-san lazily pip-installs langchain-openrouter on first use. An
    undeclared dependency is exactly what broke CI when reportlab turned out to
    be missing, so it is an extra rather than a surprise at runtime."""
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "langchain-openrouter" in pyproject
    assert "openrouter = [" in pyproject


def test_the_env_example_documents_the_switch():
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    for needle in ("OPENROUTER_API_KEY", "ESP_DEFAULT_MODEL", "openrouter/free"):
        assert needle in example, needle
    assert "sk-" not in example, "no key-shaped string belongs in a committed file"


# ------------------------------- the champion survives a model change

def test_a_model_change_does_not_look_like_an_evolved_candidate():
    """The model is part of the genome, so configuring a different one
    re-hashes every seed. serve_champion matched the committed measurement by
    hash alone, so it concluded the winner was an unreconstructable evolved
    candidate and pointed the reader at ServiceState -- when the actual cause
    was ESP_DEFAULT_MODEL.

    Every committed measurement now carries its genome, so the champion is
    rebuilt from that rather than matched by hash and the old conclusion cannot
    be reached at all. What has to survive is the honesty: the network is
    pinned to the model it was measured on, so a deployment configured for a
    different model has to be told which one it will actually call.
    """
    finished = subprocess.run(
        [sys.executable, "scripts/serve_champion.py", "--state", "no-such-state"],
        cwd=ROOT, text=True, capture_output=True,
        env={**_PROCESS_ENV, "PYTHONPATH": str(ROOT),
             "ESP_DEFAULT_MODEL": "gemini-3.5-flash-lite",
             "ESP_MODEL_TIERS": "gemini-3.5-flash-lite"})

    assert finished.returncode == 0, finished.stderr
    assert "cannot be rebuilt" not in finished.stdout + finished.stderr
    assert "extend ServiceState" not in finished.stdout + finished.stderr
    assert "pinned to gemini-3.1-flash-lite" in finished.stdout, finished.stdout
    assert "gemini-3.5-flash-lite" in finished.stdout


def test_a_measurement_with_no_genome_still_names_its_seed():
    """The old cause, kept covered. A record written before genomes were stored
    can only be matched by hash, and a changed model breaks that match -- so
    `origin` has to be consulted rather than concluding the winner is an
    unreconstructable evolved candidate."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import serve_champion

    from esp.service.state import Evaluated, ServiceState

    state = ServiceState()
    state.add(Evaluated(
        genome_hash="0" * 16,               # hashed under another model
        origin="seed:designer_shaped", fitness=0.7761, accuracy=0.8235,
        tokens=385_280, agents=4, depth=2, generation=0, measured_at="",
        model="gemini-3.1-flash-lite", genome=None))

    name, genome, record = serve_champion.champion_genome(state)
    assert name == "designer_shaped"
    assert genome is not None
    assert record.origin == "seed:designer_shaped"


def test_a_genuinely_evolved_winner_still_reports_honestly():
    """The fix must not swallow the real case: an origin that is not a seed
    cannot be rebuilt, and saying so is the point."""
    from esp.service.state import Evaluated

    sys.path.insert(0, str(ROOT / "scripts"))
    import serve_champion

    evolved = Evaluated("deadbeefdeadbeef", "mut:add_agent", 0.5, 0.8, 1000,
                        3, 2, 1, "", "")

    class _State:
        def best(self): return evolved

    with pytest.raises(SystemExit) as raised:
        serve_champion.champion_genome(_State())
    assert "evolved candidate" in str(raised.value)
