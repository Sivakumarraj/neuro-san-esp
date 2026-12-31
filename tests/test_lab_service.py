import json
from threading import Event

import pytest

from esp.review import batch, inspect_network, resume


def test_checkpoint(tmp_path):
    target = tmp_path / "journal"
    stop = Event()
    stop.set()
    with pytest.raises(InterruptedError):
        batch(target, [12, 13], 1, stop.is_set)
    stop.clear()
    a = batch(target, [12, 13], 1, stop.is_set)
    b = batch(target, [12, 13], 1, stop.is_set)
    assert a["digest"] == b["digest"]
    file = target / "12.json"
    doc = json.loads(file.read_text())
    doc["data"]["seed"] = 9
    file.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        resume(file, 12, 1)


def test_inspect():
    for key in ("12000x", "-1000", "02000", "22222", "<bad>", "0000"):
        with pytest.raises(ValueError):
            inspect_network(key, 12, None, 0)
    assert inspect_network("11111", 1, 1, 1)["calls"] == 7
