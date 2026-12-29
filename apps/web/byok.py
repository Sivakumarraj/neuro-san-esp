"""Run one reviewer request with a single provider credential in an isolated process."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ACTIVE = {}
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


def qwen_available():
    from importlib.util import find_spec
    return bool(Path(os.getenv("ESP_QWEN_FILE", "")).is_file() and find_spec("llama_cpp"))


def structural(genome):
    """Canonicalize to the fixture ladder's worker before deduplication and scoring."""
    from esp.genome.definition import Genome

    copy = Genome.from_canonical(genome.canonical())
    copy.default_model = "gemini-3.1-flash-lite"
    for agent in copy.agents.values():
        agent.model = None
    return copy


def source_for(network, snapshot):
    from esp.evolve import paid
    from esp.genome.definition import Genome
    from esp.genome.mutations import check

    if snapshot is None:
        if network == "designer":
            return paid.judged_designer()
        if network == "2cc4":
            return paid.winner()
        raise ValueError("Unknown network")
    source = Genome.from_canonical(snapshot)
    check(source)
    if source.genome_hash() != network:
        raise ValueError("Candidate identity mismatch")
    return source


def progress(progress_id):
    path = ACTIVE.get(progress_id)
    if path:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return []


def ask(provider: str, key: str, network: str, question: str, *, snapshot=None,
        progress_id=None, limit=12, candidate=None) -> dict:
    """Send the secret over stdin and discard worker diagnostics."""
    payload = {"provider": provider, "key": key, "network": network, "question": question}
    if candidate is not None:
        payload["candidate"] = candidate
    if snapshot is not None:
        payload["snapshot"] = snapshot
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
        if provider == "qwen":
            env["ESP_QWEN_FILE"] = str(Path(os.environ["ESP_QWEN_FILE"]).resolve())
        env.update({name: os.environ[name] for name in EGRESS_ENV if name in os.environ})
        env["ESP_ATTEMPT_CAP"] = str(limit if candidate is None else 0)
        if progress_id:
            ACTIVE[progress_id] = Path(scratch) / "progress.json"
            env["ESP_REVIEW_PROGRESS"] = str(ACTIVE[progress_id])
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
        finally:
            ACTIVE.pop(progress_id, None)
    return {"status": "provider_error"}


def search(*, top=5) -> dict:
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
                "--reviewer",
                "--top", str(top),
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


def reported_names(models, key):
    names = {name for group in models.values() if isinstance(group, dict)
             for name, meta in group.items() if isinstance(meta, dict)}
    return sorted(name.replace(key, "[redacted]") if key else name for name in names)


def run(provider: str, key: str, network: str, question: str, *,
        snapshot=None, candidate=None) -> dict:
    # Provider settings and model caches are process-global in the SDKs.
    # Set them here, before importing either ESP or the provider drivers.
    if provider == "qwen":
        model = "Qwen2.5-0.5B-Instruct-Q4_K_M"
        if key or not qwen_available():
            raise ValueError("Local weights required, no keys accepted")
    else:
        key_name, model = PROVIDERS[provider]
        os.environ[key_name] = key
    os.environ.update(
        {
            "ESP_ATTEMPT_CAP": os.environ.get("ESP_ATTEMPT_CAP", "12"),
            **({"ESP_PROVIDER": provider} if provider != "qwen" else {}),
            "ESP_DEFAULT_MODEL": model,
            "ESP_MODEL_TIERS": model,
            "ESP_PIN_MODELS": "1",
            "ESP_SEARCH_RESULTS": "10",
            "ESP_MAX_STEPS": "20",
            "ESP_MAX_EXECUTION_SECONDS": "90",
        }
    )
    from esp.eval import ratelimit, runner
    from esp.eval.runner import run_suite, write_network
    from esp.eval.tasks import Task, grade
    from esp.serving import conversational, graded, retarget

    if candidate is not None:
        from esp.genome.definition import Genome
        from esp.genome.mutations import check

        genome = Genome.from_canonical(candidate)
        check(genome)
        if (network != genome.genome_hash() or genome.default_model != model
                or any(a.model not in (None, model) for a in genome.agents.values())):
            raise ValueError("Experiment candidate mismatch")
        source = genome
    else:
        source = source_for(network, snapshot)
        genome = conversational(retarget(source, model, model))
    expected = graded(question)
    trial = Task("review", question, expected.answer if expected else "", 1)
    trace = []
    allowed = set(genome.agents) | {"Calculator", "CorpusSearch"}
    progress_file = os.environ.get("ESP_REVIEW_PROGRESS")

    def record(message):
        origin = message.get("origin") or []
        path = [node["tool"] for node in origin
                if isinstance(node, dict) and node.get("tool") in allowed]
        if path and len(trace) < 128 and (not trace or path != trace[-1]):
            trace.append(path)
            if progress_file:
                runner._write_atomically(Path(progress_file), json.dumps(trace))

    rendered = write_network(genome).resolve()
    config = rendered.read_text(encoding="utf-8")
    if config != genome.to_hocon():
        raise ValueError("Rendered configuration changed")
    # Only this isolated one-question worker installs a stream observer.
    runner.REVIEW_OBSERVER = record
    try:
        result = run_suite(str(rendered), [trial], workers=1, answer_limit=None,
                           **({"benchmark": True} if candidate is not None else {}))
    finally:
        runner.REVIEW_OBSERVER = None
    identity = {
        "trace": trace,
        "source_hash": source.genome_hash(),
        "genome_hash": genome.genome_hash(),
        "hocon": config,
        "hocon_sha256": hashlib.sha256(config.encode()).hexdigest(),
        "inputs_sha256": runner._input_digest([trial]),
        "retrieval_width": runner.run_settings()["search_results"],
        "attempts": ratelimit.stats()["calls"],
        "attempt_limit": ratelimit.ATTEMPT_CAP,
        "network": network, "provider": provider, "model": model,
    }
    if ratelimit.stats().get("attempt_blocked"):
        return {**identity, "status": "attempt_limit"}
    item = result.results[0]
    if item.status == "quota_exhausted":
        return {**identity, "status": "quota"}
    if item.infrastructure or not item.answer.strip() or result.requests <= 0 or result.tokens <= 0:
        message = (item.answer + " " + getattr(item, "error", "")).lower()
        for marker, reason in (
            ("resourceexhausted", "rate_limit"), ("429", "rate_limit"),
            ("quota", "rate_limit"), ("recursion limit", "step_limit"),
            ("timed out", "time_limit"), ("max_execution_seconds", "time_limit"),
            ("timeout", "time_limit"), ("exception", "agent_exception"),
        ):
            if marker in message:
                return {**identity, "status": "provider_error", "reason": reason}
        return {**identity, "status": "provider_error", "reason": "invalid_usage_or_answer"}
    if candidate is not None:
        from esp.eval.tasks import benchmark_grade as grade
    return {
        "answer": item.answer.replace(key, "[redacted]") if key else item.answer,
        **identity,
        "reported_models": reported_names(getattr(item, "reported_models", {}), key),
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
    from esp.eval.tasks import BENCHMARK_PROTOCOL, benchmark_grade, grade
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
        "benchmark_protocol": BENCHMARK_PROTOCOL,
        "benchmark_correct": benchmark_grade(task, answer) if task else None,
    }


if __name__ == "__main__":
    from contextlib import redirect_stdout

    args = json.load(sys.stdin)
    with redirect_stdout(sys.stderr):
        response = run(**args)
    print(json.dumps(response))
