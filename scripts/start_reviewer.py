"""Start a private, loopback-only reviewer session with a fresh invitation."""

import argparse
import os
import secrets
import socket
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def configure():
    sys.path.insert(0, str(ROOT))
    for key in (
        "GOOGLE_API_KEYS",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENROUTER_API_KEY",
        "ESP_WEB_SPEND_FILE",
        "ESP_NETWORKS",
    ):
        os.environ.pop(key, None)
    os.environ.update(
        ESP_NO_DOTENV="1",
        ESP_WEB_TOKEN=secrets.token_urlsafe(32),
        AGENT_TOOL_PATH=str(ROOT),
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        ESP_WEB_TRUST_PROXY="0",
        ESP_WEB_PER_CLIENT_HOURLY="60",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="test HTTP locally without opening a browser"
    )
    args = parser.parse_args()
    configure()
    import asyncio
    import http.client
    import json

    import uvicorn

    from apps.web import serve

    def check(port):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=120)

        def fetch(path, body=None):
            headers = {
                "Authorization": "Bearer " + serve.ACCESS_TOKEN,
                "Content-Type": "application/json",
            }
            conn.request("GET" if body is None else "POST", path, body, headers)
            response = conn.getresponse()
            content = response.read()
            if response.status != 200:
                raise RuntimeError(f"{path} failed with HTTP {response.status}")
            return content

        try:
            fetch("/")
            fetch("/assets/byok.js")
            info = json.loads(fetch("/api/reviewer-example"))
            print("Reviewer ready. Installed provider drivers:", ", ".join(info["providers"]))
            if info["local"]:
                reply = json.loads(fetch("/api/local", json.dumps({"question": info["question"]})))
                print(json.dumps(reply))
                if not reply["model_calls"] or not reply["correct"]:
                    raise RuntimeError("Local example failed")
            else:
                print("Optional local model missing. No cloud request made.")
        finally:
            conn.close()

    class ReviewerServer(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets)
            if not self.started:
                return
            if args.check:
                try:
                    await asyncio.to_thread(check, port)
                finally:
                    self.should_exit = True
            else:
                print("Keep this window open. Press Ctrl+C to close ESP.")
                url = f"http://127.0.0.1:{port}/#invite={serve.ACCESS_TOKEN}"
                if not await asyncio.to_thread(webbrowser.open, url):
                    print(
                        "Could not open the browser. Open this private link on this computer:", url
                    )

    app = serve.build_app(reviewer_keys=True)
    config = uvicorn.Config(app, proxy_headers=False, access_log=False, log_level="warning")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        ReviewerServer(config).run(sockets=[sock])


if __name__ == "__main__":
    main()
