"""Checkout CLI. Offline by default. Never reads credentials from a .env file."""
import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def environment():
    # Forward only OS/runtime essentials to offline subprocesses.
    keep = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "HOME", "USERPROFILE",
            "TMP", "TEMP", "TMPDIR", "LOCALAPPDATA", "APPDATA", "LANG", "VIRTUAL_ENV"}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    return dict(env, ESP_NO_DOTENV="1", PYTHONPATH=str(ROOT), AGENT_TOOL_PATH=str(ROOT),
                PYTHON_DOTENV_DISABLED="1", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["doctor", "demo", "studio", "benchmark", "report",
                                           "resume", "optimize", "audit"])
    parser.add_argument("options", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    action, opts = args.action, args.options
    env = environment()
    if action == "doctor":
        modules = ["neuro_san", "nsflow", "sklearn", "pyhocon", "numpy", "threadpoolctl"]
        missing = [m for m in modules if not importlib.util.find_spec(m)]
        print("Python", sys.version.split()[0], "missing dependencies:", missing)
        print("Docker available:", bool(shutil.which("docker")))
        print("No credentials checked. No live requests.")
        return int(bool(missing))
    if action == "demo":
        directory = ROOT / "site"
        if not (directory / "index.html").is_file():
            parser.error("Missing recorded site")
        handler = partial(SimpleHTTPRequestHandler, directory=str(directory))
        with ThreadingHTTPServer(("127.0.0.1", 8787), handler) as server:
            print("Recorded demo http://127.0.0.1:8787", flush=True)
            server.serve_forever()
    if action == "studio":
        if opts:
            parser.error("This Studio launcher is for offline inspection only.")
        with tempfile.TemporaryDirectory(prefix="esp-studio-") as scratch:
            from scripts.studio_local import serve
            command = [sys.executable, "scripts/serve_studio.py", "--no-optimizer",
                       "--scratch", scratch]
            # Suppress the generic network-wide launch instructions.
            subprocess.run(command, cwd=ROOT, env=env, check=True, stdout=subprocess.DEVNULL)
            return serve(scratch, env)
    if action == "audit":
        if not (ROOT / "runs/gemini-v2").is_dir():
            print((ROOT / "docs/answer-audit.json").read_text("utf8"))
            return 0
        return subprocess.call([sys.executable, "-m", "scripts.audit_answers", *opts],
                               cwd=ROOT, env=env)
    if action == "report":
        if opts:
            parser.error("Use benchmark --status --seed N for a different seed")
        opts = ["--status"]
    if ("--live" in opts) != ("--free-tier-confirmed" in opts):
        parser.error("Live benchmark needs both --live and --free-tier-confirmed")
    return subprocess.call([sys.executable, "-m", "scripts.three_way", *opts],
                           cwd=ROOT, env=env)


if __name__ == "__main__":
    sys.exit(main())
