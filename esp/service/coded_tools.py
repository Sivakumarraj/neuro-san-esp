"""The optimiser's tools, as neuro-san CodedTools.

The decision this file deliberately does not delegate is *what to evaluate*.
That is chosen by the surrogate and the mutation operators, in code, from
measured fitness. The language model's job is to notice that something improved
and write it up -- it never picks a candidate, never spends budget, and cannot
reach anything that deletes or sends.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from neuro_san.interfaces.coded_tool import CodedTool

from esp.service.optimizer import wake
from esp.service.state import ServiceState


class RunWake(CodedTool):
    """Run one wake and return what happened, as JSON the front agent can read."""

    async def async_invoke(self, args: dict[str, Any], sly_data: dict[str, Any]) -> str:
        """What neuro-san calls first. The work blocks for minutes, so it runs
        in a thread, where neuro-san's fallback put it, without the fallback's
        notice in the agent stream."""
        return await asyncio.to_thread(self.invoke, args, sly_data)

    def invoke(self, args: dict[str, Any], sly_data: dict[str, Any]) -> str:
        # Only wake may load mutable state, after taking the lease.
        report = wake(None)
        if report.refused:
            return json.dumps({
                "acquired": report.acquired, "evaluated_this_wake": 0,
                "improved": False, "stopped_because": report.stopped_because,
                "note": "refused to start",
            })
        state = ServiceState.load(repair=False) if report.acquired else ServiceState()

        best = state.best()
        payload = {
            "acquired": report.acquired,
            "evaluated_this_wake": report.evaluated,
            "population": len(state.evaluated),
            "generation": report.generation,
            "improved": report.improved,
            "best_fitness": report.best_fitness,
            "stopped_because": report.stopped_because,
            "exhausted_today": report.exhausted,
            "note": report.note,
            # How the candidates were chosen. A generation the Predictor could
            # not rank is a random search, and the agent reporting the wake has
            # to be able to say so.
            "selection": report.selection,
        }
        if best:
            payload["best"] = {
                "genome": best.genome_hash, "origin": best.origin,
                "accuracy": best.accuracy, "tokens": best.tokens,
                "agents": best.agents, "fitness": best.fitness,
            }
        # The run id and population size go on the bulletin board so a later
        # tool can correlate without the front agent having to relay them.
        sly_data["optimizer_wake"] = state.wakes
        return json.dumps(payload)
