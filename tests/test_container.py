"""The image must contain what the documentation tells people to run.

This is a bug that no amount of local testing finds, because everything works
in the checkout. The Dockerfile copied esp/, scripts/ and tests/ but not apps/
or registries/ -- so the image could run the offline search and could not run
the optimiser service, which is the thing SERVING.md and compose.yaml both
describe it as running. `docker compose up -d` was a documented command that
could not work.

Parsing the Dockerfile is crude, and deliberately cheaper than the alternative:
building the image on every `make validate` would take minutes to catch a
mistake that is a missing line in a COPY list.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCKERFILE = (ROOT / "Dockerfile").read_text(encoding="utf-8")
COMPOSE = (ROOT / "compose.yaml").read_text(encoding="utf-8")
HF_DOCKERFILE = (ROOT / "deploy/huggingface/Dockerfile").read_text(encoding="utf-8")


def test_review_site_image_defaults_to_key_free_replay():
    assert re.search(r"\bESP_WEB_REPLAY_ONLY=1\b", HF_DOCKERFILE)


def test_reviewer_image_ships_the_search_entry_point():
    assert "COPY scripts/offline_search.py ./scripts/" in HF_DOCKERFILE
    assert "COPY tests/fixtures ./tests/fixtures" in HF_DOCKERFILE


def copied() -> set[str]:
    """Top-level paths the image receives."""
    paths: set[str] = set()
    for line in DOCKERFILE.splitlines():
        if not line.startswith("COPY "):
            continue
        # COPY <sources...> <destination>
        parts = line.split()[1:-1]
        for part in parts:
            paths.add(part.strip("./").split("/")[0])
    return paths


def test_the_service_entry_point_is_in_the_image():
    """apps/ holds run_optimizer.py, which compose runs and the healthcheck
    calls. Without it the container starts and can do nothing."""
    assert "apps" in copied()


def test_the_registries_are_in_the_image():
    """registries/manifest.hocon is the cron schedule -- it *is* the service.
    A server started without it has no periodic interaction to fire."""
    assert "registries" in copied()


def test_every_path_the_compose_commands_need_is_copied():
    """Read the commands out of compose.yaml rather than listing them here, so
    adding a service cannot silently outrun the image."""
    needed = set()
    for command in re.findall(r"command: (.+)", COMPOSE):
        for token in command.split():
            if "/" in token and not token.startswith("-"):
                needed.add(token.strip('"').split("/")[0])
    missing = {path for path in needed if path not in copied()}
    assert not missing, f"compose runs from {missing}, which the image lacks"


def test_the_state_directory_exists_in_the_image():
    """A wake writes state after every candidate. Failing on the first write
    would throw away an evaluation that has already been paid for."""
    assert "mkdir -p /app/state" in DOCKERFILE


def test_the_state_volume_is_named_not_anonymous():
    """The population is weeks of provider budget. An anonymous volume is
    discarded by `docker compose down -v` and by most orchestrators."""
    assert "esp-state:/app/state" in COMPOSE
    assert re.search(r"^volumes:\n  esp-state:", COMPOSE, re.M)


def test_no_key_is_baked_into_the_image():
    """Keys come from the environment at run time. An image is copied around
    and pushed to registries; a key inside one is a key published."""
    for marker in ("GOOGLE_API_KEY=", "AIza", "sk-"):
        assert marker not in DOCKERFILE


def test_the_container_does_not_run_as_root():
    """An evaluation harness executes model-chosen tool calls. A small blast
    radius is cheap to have."""
    assert "USER esp" in DOCKERFILE


def test_the_image_installs_the_lockfile_and_no_dev_tools():
    """The image used to install ".[dev]" as an editable package: pytest, ruff
    and the nsflow UI in a 1.16 GB container that runs none of them, resolved
    to whatever pip picked on the day of the build."""
    for dockerfile in (DOCKERFILE, HF_DOCKERFILE):
        assert "pip install --no-cache-dir -r requirements.lock" in dockerfile
        assert "--no-deps ." in dockerfile
        installs = [line for line in dockerfile.splitlines() if line.startswith("RUN ")]
        assert not any("[dev]" in line or " -e " in line for line in installs)


def test_no_copy_source_is_excluded_from_the_build_context():
    """.dockerignore listed results/ while the Hugging Face Dockerfile copied
    it, so the only public deployment path failed to build at all."""
    ignored = {line.strip().rstrip("/") for line in
               (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
               if line.strip() and not line.startswith(("#", "!"))}
    for dockerfile in (DOCKERFILE, HF_DOCKERFILE):
        for line in dockerfile.splitlines():
            if line.startswith("COPY "):
                for source in line.split()[1:-1]:
                    top = source.strip("./").split("/")[0]
                    assert top not in ignored, f"{top} is copied and ignored"


def test_every_runtime_dependency_is_pinned_exactly():
    """A floor with no ceiling let neuro-san 0.7.5 turn the suite red on a day
    nobody changed anything. Upgrades are commits, not accidents."""
    import tomllib
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    specs = list(project["project"]["dependencies"])
    for extra in project["project"]["optional-dependencies"].values():
        specs.extend(extra)
    import re

    def pinned(spec):
        return "==" in spec or re.fullmatch(
            r"pillow @ https://github[.]com/python-pillow/Pillow/archive/"
            r"[0-9a-f]{40}[.]zip#sha256=[0-9a-f]{64}", spec
        )

    locked = (ROOT / "requirements.lock").read_text(encoding="utf8")
    specs.extend(line for line in locked.splitlines() if line.strip() and not line.startswith("#"))
    loose = [spec for spec in specs if not pinned(spec)]
    assert not loose, f"not pinned exactly: {loose}"


def test_no_service_demands_one_providers_key():
    """Every keyed service required GOOGLE_API_KEY, so `docker compose up`
    refused to start on a machine holding only a Claude or OpenAI key. The
    preflight inside the container demands the right key for the configured
    model; compose has no business picking a provider."""
    assert "?set GOOGLE_API_KEY" not in COMPOSE
    assert not re.search(r"(ANTHROPIC|OPENAI|GOOGLE)_API_KEY: \$\{\w+:\?", COMPOSE)
    assert "path: .env" in COMPOSE and "required: false" in COMPOSE


def test_a_key_never_reaches_the_build_context():
    """The Dockerfile copies named paths today; the ignore file keeps it safe
    the day somebody writes `COPY . .`."""
    ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").split()
    assert ".env" in ignored
    assert {"runs", "state", ".coverage", ".coverage.*"} <= set(ignored)
