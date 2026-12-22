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
    "SystemRoot",
    "WINDIR",
    "HTTPS_PROXY",
    "HTTP_PROXY",
    "NO_PROXY",
    "https_proxy",
    "http_proxy",
    "no_proxy",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "REQUESTS_CA_BUNDLE",
)


def mismatched_key(provider: str, key: str) -> bool:
    """Block recognizable cross-provider mistakes before forwarding a reviewer key."""
    # Specific sk- families must precede the generic OpenAI prefix.
    for prefix, owner in (("sk-ant-", "anthropic"), ("sk-or-", "openrouter"),
                          ("sk-", "openai"), ("AIza", "gemini")):
        if key.startswith(prefix):
            return owner != provider
    return False


def ask(provider: str, key: str, network: str, question: str, *,
        candidate: dict | None = None) -> dict:
    """Send the secret over stdin and discard worker diagnostics."""
    payload = {"provider": provider, "key": key, "network": network, "question": question}
    if candidate is not None:
        payload["candidate"] = candidate
    with tempfile.TemporaryDirectory(prefix="esp-byok-") as scratch:
        env = {
            "TEMP": scratch,
            "TMP": scratch,
            "USERPROFILE": scratch,
            "PYTHONUTF8": "1",
            "PATH": os.defpath,
            "HOME": scratch,
            "TMPDIR": scratch,
            "PYTHONPATH": str(ROOT),
            "PYTHONDONTWRITEBYTECODE": "1",
            "ESP_NO_DOTENV": "1",
            "AGENT_TOOL_PATH": str(ROOT),
        }
        env.update({name: os.environ[name] for name in EGRESS_ENV if name in os.environ})
        try:
            result = subprocess.run(
                [sys.executable, "-m", "apps.web.byok"],
                cwd=scratch,
                env=env,
                input=json.dumps(payload),
                text=True,
                encoding="utf-8",
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=135,
                check=False,
            )
            if result.returncode == 0:
                reply = json.loads(result.stdout)
                if isinstance(reply, dict) and (reply.get("status") or reply.get("answer")):
                    return reply
        except subprocess.TimeoutExpired:
            return {"status": "timeout"}
        except (OSError, ValueError):
            pass
    return {"status": "provider_error"}


def search() -> dict:
    """Run the same bounded offline search as the CLI, never on a user's own cache."""
    import time

    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="esp-search-") as scratch:
        env = {
            "PATH": os.defpath,
            "TMP": scratch,
            "TEMP": scratch,
            "TMPDIR": scratch,
            "HOME": scratch,
            "USERPROFILE": scratch,
            "ESP_NO_DOTENV": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUTF8": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        }
        env.update({k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ})
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/offline_search.py"),
                "--cache",
                str(ROOT / "tests/fixtures/cache"),
                "--pool",
                "200",
                "--summary",
            ],
            env=env,
            cwd=scratch,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            encoding="utf-8",
            timeout=180,
            check=True,
        )
        data = json.loads(result.stdout.splitlines()[-1])
        data["seconds"] = round(time.monotonic() - started, 2)
        return data


def run(provider: str, key: str, network: str, question: str, *,
        candidate: dict | None = None) -> dict:
    # Provider settings and model caches are process-global in the SDKs.
    # Set them here, before importing either ESP or the provider drivers.
    key_name, model = PROVIDERS[provider]
    os.environ.update(
        {
            key_name: key,
            "ESP_PROVIDER": provider,
            "ESP_DEFAULT_MODEL": model,
            "ESP_MODEL_TIERS": model,
            "ESP_PIN_MODELS": "1",
            "ESP_SEARCH_RESULTS": "10",
            "ESP_MAX_STEPS": "20",
            "ESP_MAX_EXECUTION_SECONDS": "90",
        }
    )
    from esp.eval.runner import run_suite, write_network
    from esp.eval.tasks import Task, grade
    from esp.evolve import paid
    from esp.serving import conversational, graded, retarget

    if candidate is not None:
        from esp.genome.definition import Genome
        from esp.genome.mutations import check

        genome = Genome.from_canonical(candidate)
        check(genome)
        if (network != genome.genome_hash() or genome.default_model != model
                or any(a.model not in (None, model) for a in genome.agents.values())):
            raise ValueError("Experiment candidate mismatch")
    else:
        source = paid.judged_designer() if network == "designer" else paid.winner()
        genome = conversational(retarget(source, model, model))
    expected = graded(question)
    trial = Task("review", question, expected.answer if expected else "", 1)
    result = run_suite(str(write_network(genome).resolve()), [trial], workers=1,
                       answer_limit=None, **({"benchmark": True} if candidate else {}))
    item = result.results[0]
    if item.status == "quota_exhausted":
        return {"status": "quota"}
    if item.infrastructure or not item.answer.strip() or result.requests <= 0 or result.tokens <= 0:
        message = (item.answer + " " + getattr(item, "error", "")).lower()
        for marker, reason in (
            ("resourceexhausted", "rate_limit"), ("429", "rate_limit"),
            ("quota", "rate_limit"), ("recursion limit", "step_limit"),
            ("timed out", "time_limit"), ("max_execution_seconds", "time_limit"),
            ("timeout", "time_limit"), ("exception", "agent_exception"),
        ):
            if marker in message:
                return {"status": "provider_error", "reason": reason}
        return {"status": "provider_error", "reason": "invalid_usage_or_answer"}
    if candidate:
        from esp.eval.tasks import benchmark_grade
        grade = benchmark_grade
    return {
        "answer": item.answer.replace(key, "[redacted]"),
        "genome_hash": genome.genome_hash(),
        "provider": provider,
        "model": model,
        "reported_models": [
            str(m).replace(key, "[redacted]") for m in getattr(item, "reported_models", {})
        ],
        "network": network,
        "tokens": result.tokens,
        "model_calls": result.requests,
        "seconds": result.seconds,
        "expected": expected.answer if expected else None,
        "correct": grade(expected, item.answer) if expected else None,
    }


class MissingRecord(LookupError):
    """No record matched the local question."""


def local_answer(question: str, width: int | str = 1) -> dict:
    """One registered local reader. Never use a provider as a fallback."""
    from apps.web.local_model import available
    from esp.eval import runner
    from esp.eval.corpus_tool import search
    from esp.eval.tasks import grade
    from esp.serving import graded

    if not available():
        raise FileNotFoundError("Local FLAN-T5 checkpoint missing")
    os.environ.setdefault("AGENT_TOOL_PATH", str(ROOT))
    if width == "linked":
        from apps.web.local_model import linked_context
        names, prompt = linked_context(question)
        if not names:
            raise MissingRecord
    else:
        docs = search(question, width)
        names = [d["document"] for d in docs]
        context = "\n".join(d["content"] for d in docs)
        prompt = f"question: {question} context: {context}"
    answer, usage, seconds = runner._ask(str(Path(__file__).with_name("reader.hocon")), prompt)
    calls, tokens = runner._requests(usage), runner._total_tokens(usage)
    if not answer.strip() or runner.never_answered(answer) or not calls or not tokens:
        raise RuntimeError("Local model returned no measured answer")
    task = graded(question)
    return {
        "answer": answer,
        "network": "MeridianReader",
        "provider": "local",
        "model": "google/flan-t5-small",
        "seconds": round(seconds, 3),
        "model_calls": calls,
        "tokens": tokens,
        "documents": names,
        "retrieval": width,
        "expected": task.answer if task else None,
        "correct": grade(task, answer) if task else None,
    }


if __name__ == "__main__":
    from contextlib import redirect_stdout

    args = json.load(sys.stdin)
    with redirect_stdout(sys.stderr):
        response = run(**args)
    print(json.dumps(response))
