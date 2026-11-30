"""A 12-question reviewer suite over the existing Meridian corpus."""

from __future__ import annotations

from esp.eval.tasks import Task
from esp.eval.world import build_world


def review_tasks() -> list[Task]:
    """Interleave contract comparisons and penalties spanning two incidents."""
    world = build_world()
    tasks = []
    for index in range(6):
        first, second = world.contracts[index], world.contracts[index + 20]
        if first.annual_value == second.annual_value:
            raise ValueError("the reviewer suite needs distinct contract values")
        lower = min((first, second), key=lambda contract: contract.annual_value)
        tasks.append(Task(
            f"R{2 * index + 1:02d}",
            f"Compare the annual values of contracts {first.ref} and {second.ref}. "
            "What is the client name on the lower-value contract?",
            lower.client,
            2,
            (lower.client,),
        ))
        a, b = world.incidents[index], world.incidents[index + 30]
        total = str(sum(
            incident.hours_late * world.contract(incident.contract_ref).penalty_per_hour
            for incident in (a, b)
        ))
        tasks.append(Task(
            f"R{2 * index + 2:02d}",
            f"For incidents {a.ref} and {b.ref}, apply each affected contract's "
            "hourly late-delivery rate to that incident's delay. What is the sum "
            "of the two penalties? Answer with the number only.",
            total,
            4,
            (total,),
        ))
    return tasks
