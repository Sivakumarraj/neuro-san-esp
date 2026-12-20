"""Studio never needs a provider to display the local network graphs."""

from unittest.mock import Mock

import pytest

from scripts import esp_cli, studio_local


@pytest.mark.parametrize("event", ["socket.connect", "socket.bind", "socket.sendto"])
def test_only_loopback(event):
    for host in ("127.0.0.1", "::1", "localhost"):
        studio_local.local_only(event, (None, (host, 8080)))
    for host in ("", "0.0.0.0", "::", "192.0.2.11", "remote.invalid"):
        with pytest.raises(PermissionError):
            studio_local.local_only(event, (None, (host, 8080)))


def test_no_remote_lookup():
    with pytest.raises(PermissionError):
        studio_local.local_only("socket.getaddrinfo", ("remote.invalid", 443))


def test_launcher_interrupt_stops_both_workers(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "never-forward")
    generate = Mock()
    monkeypatch.setattr(esp_cli.subprocess, "run", generate)
    ctx = Mock()
    children = [Mock(), Mock()]
    ctx.Process.side_effect = children
    monkeypatch.setattr(studio_local.multiprocessing, "get_context", lambda name: ctx)
    monkeypatch.setattr(studio_local.time, "sleep", Mock(side_effect=KeyboardInterrupt))
    assert esp_cli.main(["studio"]) == 0
    assert "--no-optimizer" in generate.call_args.args[0]
    assert "GOOGLE_API_KEY" not in generate.call_args.kwargs["env"]
    assert ctx.Process.call_count == 2
    for child, call in zip(children, ctx.Process.call_args_list, strict=True):
        role, directory, env = call.kwargs["args"]
        assert role in ("backend", "ui")
        assert not directory.exists()
        assert "GOOGLE_API_KEY" not in env
        assert env["AGENT_HEALTH_PROBE_PORT"] == "0"
        assert env["NSFLOW_HOST"] == env["NEURO_SAN_SERVER_HOST"] == "127.0.0.1"
        child.terminate.assert_called_once()
        child.join.assert_called()



def test_unexpected_listener_is_closed():
    listener = Mock()
    listener.getsockname.return_value = ("0.0.0.0", 8080)
    with pytest.raises(PermissionError):
        studio_local.check_listener(listener)
    listener.close.assert_called_once()
