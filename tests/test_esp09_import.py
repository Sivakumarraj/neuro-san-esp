import json

import pytest

from esp.review import import_tree, main
from esp.study import network, space


def test_all_exported_trees_are_unambiguous():
    for key in space():
        assert import_tree(network(key).to_hocon()) == key


def test_offline_export_explains_missing_sdk(monkeypatch, capsys):
    def missing(self):
        raise ModuleNotFoundError("not installed", name="neuro_san")

    monkeypatch.setattr(type(network("01300")), "to_hocon", missing)
    with pytest.raises(SystemExit):
        main(["export", "01300"])
    assert "Neuro-SAN" in capsys.readouterr().err


def test_import_rejects_edits_and_accepts_powershell_line_endings(tmp_path, capsys):
    text = network("01300").to_hocon()
    for bad in (
        "",
        'include file("other")\n' + text,
        text.replace("Density", "Heavy"),
        "x" * 65537,
    ):
        with pytest.raises(ValueError):
            import_tree(bad)
    path = tmp_path / "tree.hocon"
    path.write_bytes(("\ufeff" + text.replace("\n", "\r\n") + "\r\n").encode())
    main(["import", str(path)])
    result = json.loads(capsys.readouterr().out)
    assert result == {"key": "01300", "genome": network("01300").canonical()}
    path.write_bytes(b" " * 65537)
    with pytest.raises(SystemExit):
        main(["import", str(path)])
