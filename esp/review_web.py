"""Local-only, single-user review service. No URL, file or code input."""

from __future__ import annotations

import errno
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Event, Thread

from esp.review import batch, inspect_network, resume


def verified(folder: Path):
    from esp.review import SCHEMA, digest, source
    from esp.study import summarize

    summary = json.loads((folder / "summary.json").read_text("utf8"))
    seeds, steps = summary["seeds"], summary["steps"]
    if (
        summary["schema"] != SCHEMA
        or summary["source"] != source()
        or type(steps) is not int
        or not 1 <= steps <= 12
        or not 1 <= len(seeds) <= 64
        or len(set(seeds)) != len(seeds)
        or any(type(x) is not int or not 0 <= x <= 1000000 for x in seeds)
    ):
        raise ValueError("Invalid summary")
    rows = [resume(folder / f"{x}.json", x, steps) for x in seeds]
    if (
        digest([r["digest"] for r in rows]) != summary["digest"]
        or summarize([r["data"] for r in rows]) != summary["summary"]
    ):
        raise ValueError("Invalid aggregate")
    return summary


def history(folder: Path):
    """Return up to 64 recent local runs, skipping incompatible checkpoints."""
    paths = [
        p
        for p in folder.glob("*.json")
        if p.stem.isascii()
        and p.stem.isdecimal()
        and len(p.stem) <= 7
        and int(p.stem) <= 1000000
        and str(int(p.stem)) == p.stem
        and not p.is_symlink()
        and p.is_file()
    ]
    paths.sort(key=lambda p: p.stat().st_mtime_ns, reverse=True)
    seeds = []
    invalid = 0
    for path in paths[:64]:
        try:
            seed = int(path.stem)
            resume(path, seed, 8)
            seeds.append(seed)
        except (OSError, AttributeError, ValueError, TypeError, RecursionError):
            invalid += 1
    return dict(seeds=seeds, invalid=invalid)


class ReviewerServer(HTTPServer):
    # Windows SO_REUSEADDR can allow two listeners to bind the same port.
    allow_reuse_address = False


def server(folder: Path, port: int):
    stop = Event()
    job = {"status": "idle"}

    def run(seed):
        try:
            result = batch(folder / "interactive", [seed], 8, stop.is_set)
            job.update(status="done", seed=seed, digest=result["digest"])
        except InterruptedError:
            job.update(status="cancelled")
        except Exception:
            job.update(status="failed", message="Check the output directory and seed checkpoint.")

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def send(self, status, data, kind="application/json"):
            raw = data if isinstance(data, bytes) else json.dumps(data, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; "
                "script-src 'self'; frame-ancestors 'none'; base-uri 'none'",
            )
            self.end_headers()
            self.wfile.write(raw)

        def valid(self):
            host = f"127.0.0.1:{self.server.server_port}"
            if (
                self.headers.get("Host") != host
                or self.headers.get("Origin", "http://" + host) != "http://" + host
            ):
                self.send(403, {"error": "Use the local address"})
                return False
            return True

        def do_GET(self):
            if not self.valid():
                return
            try:
                if self.path in ("/", "/review.js"):
                    js = self.path != "/"
                    return self.send(
                        200,
                        Path(__file__).with_name("review.js" if js else "review.html").read_bytes(),
                        "text/javascript" if js else "text/html",
                    )
                if self.path == "/health":
                    return self.send(200, dict(ok=True, mode="deterministic"))
                if self.path == "/status":
                    return self.send(200, job.copy())
                if self.path == "/history":
                    return self.send(200, history(folder / "interactive"))
                if self.path == "/summary":
                    summary = verified(folder)
                    return self.send(200, summary)
                for prefix, path in (("/seed/", folder), ("/interactive/", folder / "interactive")):
                    if self.path.startswith(prefix):
                        seed = int(self.path.removeprefix(prefix))
                        if not 0 <= seed <= 1000000:
                            raise ValueError
                        steps = 8
                        if path == folder:
                            meta = verified(folder)
                            if seed not in meta["seeds"]:
                                raise ValueError
                            steps = meta["steps"]
                        return self.send(200, resume(path / f"{seed}.json", seed, steps))
            except (ValueError, KeyError, TypeError, AttributeError):
                return self.send(409, dict(error="Incompatible result. Reproduce in a new folder."))
            except FileNotFoundError:
                pass
            self.send(404, dict(error="Result unavailable. Run the benchmark first."))

        def do_POST(self):
            if not self.valid():
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024 or self.headers.get_content_type() != "application/json":
                    raise ValueError("Expected up to 1024 bytes of JSON")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Expected an object")
                if self.path == "/inspect":
                    return self.send(200, inspect_network(**data))
                if self.path == "/cancel":
                    stop.set()
                    return self.send(200, job.copy())
                if self.path == "/start":
                    seed = data["seed"]
                    if type(seed) is not int or not 0 <= seed <= 1000000:
                        raise ValueError("Invalid seed")
                    if job["status"] == "running":
                        return self.send(409, dict(error="Another run is in progress"))
                    stop.clear()
                    job.clear()
                    job.update(seed=seed, status="running")
                    Thread(target=run, args=(seed,), daemon=True).start()
                    return self.send(202, job.copy())
                self.send(404, dict(error="Unknown operation"))
            except (TypeError, KeyError, ValueError, RecursionError):
                self.send(400, dict(error="Check the network, job number and fault settings."))

    return ReviewerServer(("127.0.0.1", port), Handler)


def bind_reviewer(folder: Path, port: int, fallback: bool):
    try:
        return server(folder, port)
    except OSError as exc:
        if not fallback or (
            exc.errno != errno.EADDRINUSE and getattr(exc, "winerror", None) != 10048
        ):
            raise
        return server(folder, 0)


def serve(folder: Path, port: int, fallback: bool = False):
    if not (folder / "summary.json").exists():
        batch(folder, range(601, 613), 8)
    with bind_reviewer(folder, port, fallback) as httpd:
        print(f"Open http://127.0.0.1:{httpd.server_port}/", flush=True)
        httpd.serve_forever()
