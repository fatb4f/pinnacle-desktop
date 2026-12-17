"""Side-effect-free planning and serialized, bounded reconciliation for pilot 11."""

import hashlib
import json
import subprocess
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from generated import Edge, Executor, Plan, Provenance, Reader, Request, Snapshot

ROOT = Path(__file__).resolve().parent
ERRORS = (
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    OSError,
    RuntimeError,
    subprocess.SubprocessError,
)


def _encode(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _digest(value):
    return hashlib.sha256(_encode(value).encode()).hexdigest()


# Cache immutable function results only. Run one process per pinned candidate.
# Neither discovery nor execution is cached. Data enters as JSON, never CUE source.
@lru_cache(maxsize=2048)
def _eval(expression, payload):
    result = subprocess.run(
        ["cue", "export", ".", "-l", '"input"', "json:", "-", "-e", expression],
        input=payload,
        text=True,
        cwd=ROOT,
        timeout=30,
        capture_output=True,
        check=True,
    )
    return result.stdout


def _call(expression, data):
    return json.loads(_eval(expression, _encode(data)))


def _record(value, keys):
    if type(value) is not dict or set(value) != set(keys.split()):
        raise ValueError("incomplete or unexpected source components")


def observe(source):
    """Project a private transcript in memory. No content reaches the CUE CLI."""
    _record(source, "thread project title complete matches turns status messages")
    rows = []
    if type(source["messages"]) is not list:
        raise ValueError("invalid message sequence")
    for message in source["messages"]:
        _record(message, "id role components")
        parts = message["components"]
        if type(parts) is not list or not parts:
            raise ValueError("missing components")
        for part in parts:
            _record(part, "type text")
            if (
                part["type"] != "text"
                or type(part["text"]) is not str
                or not part["text"]
            ):
                raise ValueError("invalid content component")
        rows.append(
            {"id": message["id"], "role": message["role"], "digest": _digest(parts)}
        )
    # For the synthetic pilot the intent is the full ordered user text.
    # It is evidence only. It never supplies a flag, an endpoint or a plan.
    intent = [
        p["text"]
        for m in source["messages"]
        if m["role"] == "user"
        for p in m["components"]
    ]
    return Provenance.model_validate(
        source | {"messages": rows, "intent": _digest(intent)}
    ).model_dump()


def _normalize(raw):
    obj = Snapshot.model_validate(raw).model_copy(deep=True)
    ids = obj.identity
    ids.issues.sort(key=lambda i: i.number)
    for item in ids.issues:
        item.labels.sort()
    ids.labels.sort(key=lambda i: i.id)
    ids.milestones.sort(key=lambda m: m.number)
    for item in ids.milestones:
        item.members.sort()
    for links in (obj.forward, obj.reverse):
        links.sort(key=lambda edge: (edge.kind, edge.source, edge.target))
    return obj.model_dump()


def _request(snapshot, evidence, trusted, authorized):
    return Request(
        snapshot=_normalize(snapshot),
        observed=observe(evidence),
        trusted=trusted,
        authorized=authorized,
    ).model_dump()


def _plan(request):
    return Plan.model_validate(
        _call("#PlanReconciliation(input)", request)
    ).model_dump()


def plan(snapshot, *, evidence, trusted, authorized=False):
    """A hold on a malformed or unavailable input always has an empty change set."""
    try:
        return _plan(_request(snapshot, evidence, trusted, authorized))
    except ERRORS:
        return {"verdict": "hold", "changes": []}


def _discover(reader: Reader, evidence, trusted, authorized):
    primary = _request(reader.read(), evidence, trusted, authorized)
    other = _request(reader.independent(), evidence, trusted, authorized)
    if primary != other:
        raise ValueError("inconsistent discovery")
    return other


def reconcile(
    reader: Reader, executor: Executor, *, evidence, trusted, authorized=False
):
    """Admit only a fresh plan. An uncertain result retires the entire plan.

    GitHub offers no atomic graph transaction. Each successful step must be
    observed from both ends before planning again. A caller may restart this
    function after interruption. No pending write is retried in place.
    """
    attempts = 0

    def stop(reason):
        return {
            "verdict": "interrupted" if attempts else "hold",
            "attempts": attempts,
            "reason": reason,
        }

    def discover():
        return _discover(reader, evidence, trusted, authorized)

    try:
        initial = discover()
        # A partially installed module cannot mutate even a repairable graph.
        if "#VerifyConvergence" not in _call("contract.exports", {}):
            return stop("missing-verifier")
        request = initial
        remaining = None
        while True:
            proposed = _plan(request)
            changes = proposed["changes"]
            if proposed["verdict"] == "hold":
                return stop("conflict")
            if remaining is not None and changes != remaining:
                return stop("postcondition-drift")
            if proposed["verdict"] == "pass":
                if changes or _call("#VerifyConvergence(input)", request) is not True:
                    return stop("verification-failed")
                return {"verdict": "pass", "attempts": attempts, "reason": "verified"}
            if not changes or attempts >= len(_call("edges", {})):
                return stop("invalid-plan")
            current = discover()
            bound = {"prior": request, "current": current, "proposed": proposed}
            if (
                _call(
                    "#CheckPreconditions(input.prior, input.current, input.proposed)",
                    bound,
                )
                is not True
            ):
                return stop("stale-preconditions")
            edge = Edge.model_validate(changes[0])
            attempts += 1
            executor.apply(edge)
            remaining = changes[1:]
            request = discover()
            # Only this edge and provider timestamps may change. In particular,
            # a second writer cannot add a different subset unnoticed.
            expected = deepcopy(current)
            for direction in ("forward", "reverse"):
                expected["snapshot"][direction].append(edge.model_dump())
            expected["snapshot"]["revision"] = request["snapshot"]["revision"]
            expected["snapshot"] = _normalize(expected["snapshot"])
            if request != expected:
                return stop("unexpected-postcondition")
    except ERRORS as exc:
        return stop(type(exc).__name__)


def baseline():
    """Offline control using public pins only. Does not observe a provider."""
    fields = _call("{identity: pins, forward: edges, reverse: edges}", {})
    return dict(complete=True, errors=[], revision="offline-control", **fields)


def evidence():
    """Invented test values only. No real conversation identifiers or content."""
    return {
        "thread": "synthetic",
        "project": "synthetic-host",
        "title": "Host | Pilot | Governance",
        "complete": True,
        "matches": 1,
        "turns": 1,
        "status": "completed",
        "messages": [
            {
                "id": "a",
                "role": "user",
                "components": [{"type": "text", "text": "Offline sample"}],
            },
            {
                "id": "b",
                "role": "assistant",
                "components": [{"type": "text", "text": "Received"}],
            },
        ],
    }


def trusted():
    """Synthetic expectation. Real callers supply independently approved private pins."""
    return observe(evidence())
