"""Install the operator budget before the scheduled agent can make its first call."""

import runpy
import sys

from esp.eval import ratelimit
from esp.service import attempt_budget


def main() -> int:
    try:
        attempt_budget.status()
    except attempt_budget.Unavailable as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if not ratelimit.install():
        print("Gemini driver unavailable", file=sys.stderr)
        return 1
    ratelimit.install_others()
    runpy.run_module("neuro_san.service.main_loop.server_main_loop", run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
