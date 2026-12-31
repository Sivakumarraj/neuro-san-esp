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
