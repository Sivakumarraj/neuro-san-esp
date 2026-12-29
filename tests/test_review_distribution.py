"""Distribution safeguards for private local files and review links."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_private_files_excluded_from_distribution():
    for filename in (".gitignore", ".dockerignore"):
        rules = (ROOT / filename).read_text(encoding="utf8").splitlines()
        for pattern in (".env.*", "*.pem", "*.key", "debug.log", "nss_local.db*"):
            assert pattern in rules, (filename, pattern)
        assert rules.index("!.env.example") > rules.index(".env.*")


def test_local_review_links_resolve():
    for page in [*ROOT.glob("*.md"), *ROOT.glob("docs/**/*.md"),
                 *ROOT.glob("apps/**/*.md"), *ROOT.glob("deploy/**/*.md"),
                 *ROOT.glob(".github/**/*.md")]:
        name = page.relative_to(ROOT)
        for link in re.findall(r"\]\(([^()\s]+)\)", page.read_text(encoding="utf8")):
            path = link.partition("#")[0]
            if path and ":" not in path:
                assert (page.parent / path).exists(), (name, link)


def test_reviewer_first_run_instructions():
    launcher = (ROOT / "Start-ESP.cmd").read_text("utf8")
    guide = (ROOT / "docs/REVIEWER.md").read_text("utf8")
    assert "vcpkg" in guide and "vcpkg" in launcher
    assert "Get-Content .esp-python-path" not in (ROOT / "docs/THREE-WAY.md").read_text("utf8")
    container = (ROOT / ".devcontainer/devcontainer.json").read_text("utf8")
    assert "|| true" not in container
    assert "scripts.esp_cli doctor" in container
    hosted = (ROOT / "deploy/huggingface/README.md").read_text("utf8")
    assert "-f deploy/huggingface/Dockerfile" in hosted
    offline = (ROOT / "Makefile").read_text("utf8").split("\noffline:\n")[1].splitlines()[0]
    assert "--cache tests/fixtures/cache" in offline


def test_experiment_resumes_only_its_predecessor():
    workflow = (ROOT / ".github/workflows/experiment.yml").read_text("utf8")
    assert "gh run list" not in workflow
    assert 'gh run download "$PREDECESSOR"' in workflow
    assert 'expected_sha="$GITHUB_SHA"' in workflow
    assert 'predecessor="$GITHUB_RUN_ID"' in workflow
    assert workflow.index("scripts/experiment_resume.py") < workflow.index("timeout 320m")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows batch launcher")
def test_launcher_explains_missing_headers(tmp_path):
    launcher = tmp_path / "Start-ESP.cmd"
    shutil.copyfile(ROOT / launcher.name, launcher)
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", ".venv"],
                   check=True, cwd=tmp_path)
    result = subprocess.run([str(launcher), "--check"], cwd=tmp_path, capture_output=True,
                            text=True, env={**os.environ, "C_INCLUDE_PATH": "", "LIBRARY_PATH": ""})
    assert result.returncode != 0
    assert "vcpkg JPEG and zlib" in result.stdout
    assert "site" in result.stdout


@pytest.mark.skipif(os.name != "posix", reason="Devcontainer runs on Linux")
def test_devcontainer_reports_install_failure(tmp_path):
    config = (ROOT / ".devcontainer/devcontainer.json").read_text("utf8")
    command = json.loads(next(line for line in config.splitlines()
                              if '"postCreateCommand"' in line).split(":", 1)[1].rstrip(","))
    for name, code in [("sudo", 0), ("python", 7), ("cp", 0)]:
        stub = tmp_path / name
        stub.write_text(f"#!/bin/sh\nexit {code}\n")
        stub.chmod(0o700)
    result = subprocess.run(["/bin/sh", "-c", command], cwd=tmp_path, env={"PATH": str(tmp_path)})
    assert result.returncode == 7
