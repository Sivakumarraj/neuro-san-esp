"""Run one reviewer request with a single provider credential in an isolated process."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROVIDERS = {
    "gemini": ("GOOGLE_API_KEY", "gemini-3.5-flash-lite"),
    "openai": ("OPENAI_API_KEY", "gpt-5.4-mini"),
    "anthropic": ("ANTHROPIC_API_KEY", "claude-sonnet"),
    "openrouter": ("OPENROUTER_API_KEY", "openrouter/free"),
}
EGRESS_ENV = (
    "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "no_proxy",
    "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE",
)


def ask(provider: str, key: str, network: str, question: str) -> dict:
    """Send the secret over stdin and discard worker diagnostics."""
    with tempfile.TemporaryDirectory(prefix="esp-byok-") as scratch:
        env = {
            "PATH": os.defpath, "HOME": scratch, "TMPDIR": scratch,
            "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1",
            "ESP_NO_DOTENV": "1", "AGENT_TOOL_PATH": str(ROOT),
        }
        env.update({name: os.environ[name] for name in EGRESS_ENV if name in os.environ})
        try:
            result = subprocess.run(
                [sys.executable, "-m", "apps.web.byok"], cwd=scratch, env=env,
                input=json.dumps({"provider": provider, "key": key, "network": network,
                                  "question": question}),
                text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=135, check=False,
            )
            if result.returncode == 0:
                return json.loads(result.stdout)
        except subprocess.TimeoutExpired:
            return {"status": "timeout"}
        except (OSError, ValueError):
            pass
    return {"status": "provider_error"}


def run(provider: str, key: str, network: str, question: str) -> dict:
    # Provider settings and model caches are process-global in the SDKs.
    # Set them here, before importing either ESP or the provider drivers.
    key_name, model = PROVIDERS[provider]
    os.environ.update({
        key_name: key, "ESP_PROVIDER": provider, "ESP_DEFAULT_MODEL": model,
        "ESP_MODEL_TIERS": model, "ESP_PIN_MODELS": "1", "ESP_SEARCH_RESULTS": "10",
        "ESP_MAX_STEPS": "20", "ESP_MAX_EXECUTION_SECONDS": "90",
    })
    from esp.eval.runner import run_suite, write_network
    from esp.eval.tasks import Task, score
    from esp.evolve import paid
    from esp.serving import conversational, graded, retarget

    source = paid.judged_designer() if network == "designer" else paid.winner()
    genome = conversational(retarget(source, model, model))
    expected = graded(question)
    trial = Task("review", question, expected.answer if expected else "", 1)
    result = run_suite(str(write_network(genome).resolve()), [trial], workers=1)
    item = result.results[0]
    if item.status == "quota_exhausted":
        return {"status": "quota"}
    if item.infrastructure or not item.answer.strip() or not result.requests:
        return {"status": "provider_error"}
    return {
        "answer": item.answer.replace(key, "[redacted]"),
        "provider": provider, "model": model, "network": network,
        "tokens": result.tokens, "model_calls": result.requests, "seconds": result.seconds,
        "expected": expected.answer if expected else None,
        "correct": score(expected.answer, item.answer) if expected else None,
    }


if __name__ == "__main__":
    from contextlib import redirect_stdout

    args = json.load(sys.stdin)
    with redirect_stdout(sys.stderr):
        response = run(**args)
    print(json.dumps(response))
