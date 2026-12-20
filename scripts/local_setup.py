"""Cache verified Qwen weights, then start the private reviewer without API keys."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen

from apps.web.qwen_chat import DIGEST

URL = ("https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/"
       "9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf")


def verified(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == DIGEST


def install(target):
    if target.exists():
        if not verified(target):
            raise ValueError(f"Wrong checkpoint at {target}. Check the path or move it aside.")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    print("Downloading the 491 MB Qwen checkpoint from Hugging Face...", flush=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        pending = Path(folder) / "download"
        with urlopen(URL, timeout=120) as source, pending.open("wb") as output:
            shutil.copyfileobj(source, output)
        if not verified(pending):
            raise ValueError("Incomplete or modified Qwen checkpoint")
        pending.replace(target)


def main():
    import llama_cpp

    if llama_cpp.__version__ != "0.3.38":
        raise RuntimeError("Install the pinned qwen extra first")
    default = Path.home() / ".cache" / "neuro-san-esp" / "qwen-0.5b-q4_k_m.gguf"
    path = Path(os.environ.get("ESP_QWEN_FILE", default)).resolve()
    install(path)
    os.environ["ESP_QWEN_FILE"] = str(path)
    return subprocess.call([sys.executable, "scripts/start_reviewer.py", *sys.argv[1:]])


if __name__ == "__main__":
    raise SystemExit(main())
