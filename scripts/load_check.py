"""Run a local HTTP load check with a simulated provider and a temporary budget."""

import argparse
import http.client
import json
import math
import os
import socket
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import uvicorn


def exercise(app, method, paths, count, concurrency):
    """Start a loopback-only server. No configurable external target."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 30
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("Loopback server did not start")
                time.sleep(0.01)

            def request(i):
                client = http.client.HTTPConnection(*sock.getsockname(), timeout=30)
                started = time.perf_counter()
                try:
                    body = '{"question":"Who manages D08?"}' if method == "POST" else None
                    client.request(method, paths[i % len(paths)], body, {
                        "Content-Type": "application/json", "Authorization": "Bearer load-test"})
                    response = client.getresponse()
                    if not response.read():
                        raise RuntimeError("Empty response")
                    return response.status, 1000 * (time.perf_counter() - started)
                finally:
                    client.close()

            start = time.perf_counter()
            with ThreadPoolExecutor(concurrency) as workers:
                results = list(workers.map(request, range(count)))
            elapsed = time.perf_counter() - start
        finally:
            server.should_exit = True
            thread.join(timeout=15)
            if thread.is_alive():
                raise RuntimeError("Loopback server did not stop")
    times = sorted(t for _, t in results)
    return {"requests": count, "concurrency": concurrency,
            "status": dict(Counter(code for code, _ in results)),
            "requests_per_second": round(count / elapsed, 2),
            "latency_ms": {f"p{p}": round(times[math.ceil(p * count / 100) - 1], 2)
                           for p in (50, 95, 99)}}


def run(count, clients):
    from apps.web import serve
    from esp.eval import ratelimit
    from esp.service import attempt_budget

    limit = count // 2
    attempt_budget.initialize(limit)
    calls = []

    def simulated(network, question):
        ratelimit.reserve_attempt()
        calls.append(1)
        time.sleep(0.015)
        return "J. Vasquez", {}, 0.015

    replay = exercise(serve.build_app(replay_only=True), "GET",
                      ["/health", "/", "/replay"], count, clients)
    with patch.object(serve, "_ask", simulated):
        asks = exercise(serve.build_app(), "POST", ["/ask"], count, clients)
        restart = exercise(serve.build_app(), "POST", ["/ask"], clients, clients)
    used = attempt_budget.status()["used"]
    if (replay["status"] != {200: count}
            or asks["status"] != {200: limit, 429: count - limit}
            or restart["status"] != {429: clients} or used != limit or len(calls) != limit):
        raise RuntimeError(f"Unexpected load result: {replay}, {asks}, {restart}, {used}")
    print(json.dumps({"provider": "simulated", "replay": replay, "asks": asks,
                      "after_restart": restart, "attempts": used}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--concurrency", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.concurrency <= 64 or not 2 <= args.requests <= 10000:
        parser.error("Use 1 to 64 clients and 2 to 10000 requests")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        settings = {k: v for k, v in os.environ.items() if not k.startswith("ESP_")
                    and not k.endswith(("_API_KEY", "_API_KEYS"))}
        settings.update(ESP_NO_DOTENV="1", ESP_WEB_TOKEN="load-test",
                        ESP_STATE=directory, ESP_RENDERED_NETWORKS=str(root / "networks"),
                        ESP_WEB_SPEND_FILE=str(root / "web.json"),
                        ESP_WEB_MAX_QUESTIONS=str(args.requests * 2),
                        ESP_WEB_PER_CLIENT_HOURLY=str(args.requests * 2),
                        ESP_ATTEMPT_DB=str(root / "attempts.db"))
        with patch.dict(os.environ, settings, clear=True):
            run(args.requests, args.concurrency)


if __name__ == "__main__":
    main()
