"""Exact, evidence-backed calculations for three Meridian contract question types.

The reader consumes the published document text. A complete inventory is needed
for depot sums because a partial search cannot certify that all incidents were seen.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Set
from dataclasses import dataclass
from typing import Any

from neuro_san.interfaces.coded_tool import CodedTool

_SUFFIX = r" Answer with the number only\."
_FORMS = {
    "difference": r"Incidents (INC-\d+) and (INC-\d+) both ran late\. Charging each at its "
                  r"own contract's late-delivery penalty rate, by how much does the larger "
                  r"penalty exceed the smaller\?",
    "pair": r"Charging incidents (INC-\d+) and (INC-\d+) each at its own contract's "
            r"late-delivery penalty rate, what is the total penalty owed for the two\?",
    "depot": r"Charging every incident on contracts serviced by depot (D\d\d) at its own "
             r"contract's late-delivery penalty rate, what is the total penalty owed\?",
}
ROUTES = tuple(_FORMS)


class EvidenceError(ValueError):
    """The available text cannot support an exact answer."""


@dataclass(frozen=True)
class Request:
    kind: str
    refs: tuple[str, ...]


def request(question: str) -> Request | None:
    for kind, pattern in _FORMS.items():
        match = re.fullmatch(pattern + _SUFFIX, question.strip())
        if match:
            return Request(kind, match.groups())
    return None


@dataclass(frozen=True)
class Term:
    incident: str
    contract: str
    depot: str
    hours: int
    rate: int


@dataclass(frozen=True)
class Calculation:
    amount: int
    evidence: tuple[Term, ...]


def _field(body: str, key: str, pattern: str) -> str:
    values = [line.removeprefix(key) for line in body.splitlines() if line.startswith(key)]
    if len(values) != 1 or not (found := re.fullmatch(pattern, values[0])):
        raise EvidenceError(f"Missing, invalid or ambiguous {key.strip()}")
    return found[1]


@dataclass(frozen=True)
class Ledger:
    terms: Mapping[str, Term]

    @classmethod
    def from_documents(cls, docs: Mapping[str, str], *, manifest: Set[str]) -> Ledger:
        if not manifest or set(docs) != manifest:
            raise EvidenceError("Incomplete or unexpected document inventory")
        contracts = {}
        incidents = {}
        for name, body in docs.items():
            if name.startswith("contract-"):
                ref = _field(body, "Contract ", r"(C-\d+)")
                if name != f"contract-{ref}.txt":
                    raise EvidenceError("Conflicting contract identity")
                depot = _field(body, "Serviced by depot: ", r"(D\d\d)")
                rate = _field(body, "Late-delivery penalty: ", r"([0-9]{1,12}) per hour")
                contracts[ref] = (depot, int(rate))
            elif name.startswith("incident-"):
                ref = _field(body, "Incident ", r"(INC-\d+) \(\d{4}\)")
                if name != f"incident-{ref}.txt":
                    raise EvidenceError("Conflicting incident identity")
                contract = _field(body, "Affected contract: ", r"(C-\d+)")
                hours = _field(body, "Hours late: ", r"([0-9]{1,9})")
                incidents[ref] = (contract, int(hours))
        terms = {}
        for ref, (contract, hours) in sorted(incidents.items()):
            if contract not in contracts:
                raise EvidenceError("Missing contract " + contract)
            depot, rate = contracts[contract]
            terms[ref] = Term(ref, contract, depot, hours, rate)
        return cls(terms)

    def verify(self, question: str) -> Calculation:
        query = request(question)
        if query is None:
            raise EvidenceError("Unsupported question")
        if query.kind == "depot":
            terms = tuple(t for t in self.terms.values() if t.depot == query.refs[0])
            if not terms:
                raise EvidenceError("No supporting incidents")
        else:
            if len(set(query.refs)) != 2 or any(i not in self.terms for i in query.refs):
                raise EvidenceError("Two distinct documented incidents required")
            terms = tuple(self.terms[i] for i in query.refs)
        costs = [t.hours * t.rate for t in terms]
        amount = abs(costs[0] - costs[1]) if query.kind == "difference" else sum(costs)
        return Calculation(amount, terms)


class PenaltyTool(CodedTool):
    """The host supplies a validated, per-corpus ledger via the private channel."""

    def invoke(self, args: dict[str, Any], sly_data: dict[str, Any]) -> str:
        sly_data.pop("penalty_evidence", None)
        sly_data["penalty_calls"] = sly_data.get("penalty_calls", 0) + 1
        ledger = sly_data.get("penalty_ledger")
        if not isinstance(ledger, Ledger):
            return "Error: missing verified ledger"
        try:
            result = ledger.verify(str(args.get("question", "")))
        except EvidenceError as exc:
            return f"Error: {exc}"
        sly_data["penalty_evidence"] = result.evidence
        return str(result.amount)

    async def async_invoke(self, args: dict[str, Any], sly_data: dict[str, Any]) -> str:
        return self.invoke(args, sly_data)
