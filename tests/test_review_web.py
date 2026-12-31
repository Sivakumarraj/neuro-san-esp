import json
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from esp.review_web import server


def test_local(tmp_path):
    with server(tmp_path, 0) as app:
        thread = Thread(target=app.serve_forever, daemon=True)
        thread.start()
        try:
            url = "http://127.0.0.1:" + str(app.server_port)

            def post(path, obj, origin=url):
                req = Request(
                    url + path,
                    json.dumps(obj).encode(),
                    {"Origin": origin, "Content-Type": "application/json"},
                )
                with urlopen(req, timeout=5) as result:
                    return json.load(result)

            assert post("/inspect", dict(key="11111", job=5, fail=None, retries=0))["calls"] == 6
            for bad, status in [
                (Request(url + "/../.env"), 404),
                (Request(url + "/health", headers={"Host": "other.net"}), 403),
            ]:
                with pytest.raises(HTTPError) as exc:
                    urlopen(bad, timeout=3)
                assert exc.value.code == status
            with pytest.raises(HTTPError) as exc:
                post("/inspect", {}, "https://example.org")
            assert exc.value.code == 403
            with pytest.raises(HTTPError) as exc:
                post("/inspect", dict(key="02000", job=5, fail=None, retries=0))
            assert exc.value.code == 400
        finally:
            app.shutdown()
            thread.join()


def test_short_and_tamper(tmp_path):
    from esp.review import batch

    result = batch(tmp_path, [605], 3)
    with server(tmp_path, 0) as srv:
        t = Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            url = f"http://127.0.0.1:{srv.server_port}"
            with urlopen(url + "/seed/605", timeout=5) as response:
                assert json.load(response)["data"]["steps"] == 3
            result["summary"]["guided"]["miss"] = 99
            (tmp_path / "summary.json").write_text(json.dumps(result))
            with pytest.raises(HTTPError) as error:
                urlopen(url + "/summary", timeout=5)
            assert error.value.code == 409
        finally:
            srv.shutdown()
            t.join()


def test_history_survives_restart_without_trusting_file_names(tmp_path):
    from esp.review import batch

    history = tmp_path / "interactive"
    batch(history, [22, 24], 8)
    (history / "23.json").write_text("{}")
    (history / "999999999.json").write_text("{}")
    (history / "private.json").write_text("secret")
    with server(tmp_path, 0) as srv:
        thread = Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{srv.server_port}/history", timeout=5) as response:
                data = json.load(response)
                assert sorted(data["seeds"]) == [22, 24]
                assert data["invalid"] == 1
                assert "secret" not in str(data)
        finally:
            srv.shutdown()
            thread.join()


def test_cross_study_output_is_rejected_before_any_write(tmp_path):
    from esp.review import batch
    from esp.schedule import run

    path = tmp_path / "summary.json"
    path.write_text('{"protocol":"other"}')
    for action in (lambda: batch(tmp_path, [25], 3), lambda: run(tmp_path, [25])):
        with pytest.raises(ValueError, match="output directory"):
            action()
        assert path.read_text() == '{"protocol":"other"}'
        assert not (tmp_path / "25.json").exists()


def test_launcher_falls_back_only_for_occupied_ports(tmp_path):
    from esp.review_web import bind_reviewer

    with server(tmp_path, 0) as existing:
        port = existing.server_port
        with pytest.raises(OSError):
            bind_reviewer(tmp_path, port, False)
        with bind_reviewer(tmp_path, port, True) as alternate:
            assert alternate.server_address[0] == "127.0.0.1"
            assert alternate.server_port != port
    with bind_reviewer(tmp_path, port, True) as available:
        assert available.server_port == port
