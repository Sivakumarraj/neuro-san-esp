"""Distribution safeguards for private local files and review links."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_private_files_excluded_from_distribution():
    for filename in (".gitignore", ".dockerignore"):
        rules = (ROOT / filename).read_text(encoding="utf8").splitlines()
        for pattern in (".env.*", "*.pem", "*.key", "debug.log", "nss_local.db*"):
            assert pattern in rules, (filename, pattern)
        assert rules.index("!.env.example") > rules.index(".env.*")


def test_local_review_links_resolve():
    for name in ("README.md", "docs/SUBMISSION.md"):
        page = ROOT / name
        for link in re.findall(r"\]\(([^()\s]+)\)", page.read_text(encoding="utf8")):
            path = link.partition("#")[0]
            if path and ":" not in path:
                assert (page.parent / path).exists(), (name, link)
