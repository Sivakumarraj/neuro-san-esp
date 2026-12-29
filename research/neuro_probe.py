"""Drive the actual in-process SDK using its own offline mock model."""

import json
import os
import sys
from pathlib import Path

import neuro_san


def offline(event, args):
    if event == "socket.connect" and args[1][0] not in ("127.0.0.1", "::1"):
        raise OSError("No external connections in the offline SDK probe")


def main():
    os.environ.update(ESP_NO_DOTENV="1", PYTHON_DOTENV_DISABLED="1")
    sys.addaudithook(offline)
    from scripts.smoke_inprocess import run

    config = Path(neuro_san.__file__).parent / "registries/chat_mock_llm_echo.hocon"
    r = run(str(config), "ESP09-probe")
    assert "ESP09-probe" in r["answer"]
    print(json.dumps(r))


if __name__ == "__main__":
    main()
