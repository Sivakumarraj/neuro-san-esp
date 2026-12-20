"""One tool dispatch after a network response. No grades, task IDs or model calls."""
from dataclasses import dataclass

from esp.eval.penalty_tool import ROUTES, Ledger, PenaltyTool, Term, request


@dataclass(frozen=True)
class Decision:
    reply: str
    status: str
    evidence: tuple[Term, ...] = ()


@dataclass(frozen=True)
class Policy:
    """An immutable set of enabled verification routes, applied to any base network."""

    routes: tuple[str, ...] = ()

    def __post_init__(self):
        if len(set(self.routes)) != len(self.routes) or set(self.routes) - set(ROUTES):
            raise ValueError("Unknown or duplicate verification route")

    def apply(self, question: str, reply: str, ledger: Ledger) -> Decision:
        query = request(question)
        if not query or query.kind not in self.routes:
            return Decision(reply, "unchanged")
        private = {"penalty_ledger": ledger}
        result = PenaltyTool().invoke({"question": question}, private)
        if result.startswith("Error:"):
            return Decision("", "review")
        return Decision(result, "verified" if result == reply.strip() else "repaired",
                        private["penalty_evidence"])
