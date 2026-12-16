"""Cross-check the public simulation functions against independent expectations."""

from collections import Counter
from itertools import batched, product
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = ["focus_left", "focus_right", "focus_up", "focus_down"]
TRANSITIONS = {
    "disconnected": {"connect": "connecting"},
    "connecting": {"connected": "registering", "failure": "degraded", "stop": "stopping"},
    "registering": {"verified": "ready", "failure": "degraded", "stop": "stopping"},
    "ready": {"uncertain": "degraded", "failure": "degraded", "stop": "stopping"},
    "degraded": {"newEpoch": "connecting", "stop": "stopping"},
    "stopping": {"stopped": "disconnected"},
}


def export(expr, **data):
    command = ["cue", "export", ".", "-e", expr]
    if data:
        command.extend(["json:", "-"])
    return json.loads(subprocess.check_output(command, cwd=ROOT, text=True,
                                              input=json.dumps(data) if data else None))


def expected(r):
    if (r["action"] not in ALLOWED or r["phase"] != "ready" or r["lock"] != "unlocked"
            or not r["authorized"] or not r["fresh"] or r["epoch"] != r["observedEpoch"]):
        return "deny"
    if not (r["eligible"] and r["sameOutput"]):
        return "noop"
    return "busy" if r["queueFull"] else "enqueue"


def requests(strategy):
    axes = strategy["booleans"]
    for phase, lock, action in product(strategy["phases"], strategy["locks"], strategy["actions"]):
        for bits in product((True, False), repeat=len(axes)):
            facts = dict(zip(axes, bits, strict=True))
            observed = 10 if facts.pop("currentEpoch") else 9
            yield dict(phase=phase, lock=lock, action=action, epoch=10, observedEpoch=observed, **facts)


def check_controller():
    strategy = export("testing.strategy")
    if (strategy["liveDispatchEnabled"] is not False or strategy["initial"] != "disconnected"
            or strategy["transitions"] != TRANSITIONS or strategy["phases"] != sorted(TRANSITIONS)
            or sorted(strategy["locks"]) != ["locked", "unknown", "unlocked"]
            or strategy["allow"] != ALLOWED or strategy["actions"] != ALLOWED + ["Quit", "unknown"]):
        raise ValueError("Unexpected controller domain, transition graph or live dispatch setting")

    edges = [(phase, event, target) for phase, events in TRANSITIONS.items()
             for event, target in events.items()]
    actual = export("[for e in edges {#Advance(e[0], e[1])}]", edges=edges)
    if actual != [e[2] for e in edges]:
        raise ValueError("Unexpected controller transition")

    counts = Counter()
    # Limit peak CUE evaluation memory. No generated request rows are persisted.
    for batch in batched(requests(strategy), 192):
        decisions = export("[for r in requests {#Admit(r)}]", requests=batch)
        for request, result in zip(batch, decisions, strict=True):
            if expected(request) != result:
                raise ValueError(f"Admission mismatch for {request} got {result}")
        counts.update(decisions)
    counts["total"] = counts.total()
    if dict(counts) != strategy["counts"] or counts["total"] != 6912:
        raise ValueError(f"Unexpected admission distribution {counts}")

    ready = dict(phase="ready", lock="unlocked", action="focus_left", epoch=10, observedEpoch=10,
                 authorized=True, fresh=True, sameOutput=True, eligible=True, queueFull=False)
    changes = [
        ({}, "attempt"), ({"queueFull": True}, "attempt"), ({"eligible": False}, "noop"),
        ({"sameOutput": False}, "noop"), ({"action": "focus_up"}, "denied"),
        ({"epoch": 11, "observedEpoch": 11}, "denied"), ({"observedEpoch": 9}, "denied"),
        ({"fresh": False}, "denied"), ({"phase": "degraded"}, "denied"),
        ({"authorized": False, "eligible": False}, "denied"), ({"lock": "unknown"}, "denied"),
        ({"lock": "locked"}, "denied"),
    ]
    rows = [[ready, ready | delta, True, want] for delta, want in changes]
    rows.extend([[ready, ready, False, "noop"], [ready | {"queueFull": True}, ready, True, "denied"]])
    actual = export("[for r in cases {#Recheck(r[0], r[1], r[2])}]", cases=rows)
    if actual != [row[3] for row in rows]:
        raise ValueError(f"Unexpected pre-mutation decisions {actual}")

    return dict(counts=dict(counts), transitions=sum(map(len, TRANSITIONS.values())), rechecks=len(rows))


if __name__ == "__main__":
    print(json.dumps(check_controller(), sort_keys=True))
