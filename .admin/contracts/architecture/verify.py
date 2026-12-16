"""Check the proposal model, the rendered document and rejected changes offline."""

import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent


def cue(*args, data=None):
    return subprocess.run(
        ["cue", *args], cwd=ROOT, input=data, check=True, stdout=subprocess.PIPE
    ).stdout


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_document(model):
    text = cue("export", ".", "-e", "proposal", "--out", "text")
    require(text == (ROOT / "README.md").read_bytes(), "Regenerate README.md")
    # Explicit file mode loads no other CUE fragments. Sorting the JSON keys
    # prevents the rendering contract from relying on map insertion order.
    snapshot = json.dumps({"architecture": model}, sort_keys=True).encode()
    rebuilt = cue("export", "render.cue", "json:", "-", "-e", "proposal",
                  "--out", "text", data=snapshot)
    require(text == rebuilt, "The isolated export lost proposal semantics")
    body = rebuilt.decode()
    require(model["status"] == "proposed", "Proposal status changed")
    for choice in model["intent"]["choices"]:
        for field in ("topic", "decision", "reason", "tradeoff"):
            require(choice[field] in body, f"Lost {field} in {choice['topic']}")
    for edge in model["delivery"]["edges"]:
        require(edge["payload"] in body, f"Missing edge {edge}")
    for rule in model["control"]["admission"]["rules"]:
        require(rule["condition"] in body, f"Missing rule {rule['check']}")
    for phase, events in model["control"]["transitions"].items():
        for event, target in events.items():
            row = f"| {phase} | {event} | {target} |"
            require(row in body, f"Lost transition {row}")
    for gate in model["baseline"]["migration"]["beforeRemovingExtension"]:
        require(gate in body, f"Lost migration gate {gate}")
    return len(rebuilt)


def check_reference(model):
    ref = model["verification"]["reference"]
    require(ref == json.loads(cue("export", ".", "-e", "evaluation")),
            "The exported evidence differs from evaluation")
    require(ref["counts"] == {"mappings": 4, "dispatch": 16, "policyChecks": 4},
            "Review reference coverage")
    require(ref["liveGate"] == "deny", "Synthetic admission enabled live dispatch")
    require(model["observed"]["binding"] == "pyo3"
            and model["observed"]["builder"] == "maturin"
            and not any(model["baseline"]["requires"].values()),
            "Observed dependencies and the proposed baseline were conflated")
    ids = model["projections"]["bus"]["allow"]
    require(set(ids) == {key for key, result in ref["cases"].items()
                         if result == "enqueue"}, "Dispatch domain mismatch")
    return ref["counts"]


# A failure must identify the changed field. Syntax and import errors do not count.
INVALID = [
    ('architecture: baseline: requires: pyo3: true', 'pyo3'),
    ('architecture: baseline: requires: maturin: true', 'maturin'),
    ('architecture: baseline: requires: steel: true', 'steel'),
    ('architecture: projections: bus: eval: true', 'eval'),
    ('architecture: projections: bus: allow: ["quit"]', 'allow'),
    ('architecture: control: liveDispatchEnabled: true', 'liveDispatchEnabled'),
    ('architecture: baseline: telemetry: retainTitle: true', 'retainTitle'),
    ('bad: #DispatchRequest & {action_id:"quit"}', 'action_id'),
    ('bad: #DispatchRequest & {action_id:"focus_left", authorized:true}', 'authorized'),
    ('bad: #DispatchReceipt & {ticket:18446744073709551616}', 'ticket'),
    ('bad: #Completion & {ticket:0, action_id:"focus_left", outcome:"queued"}', 'outcome'),
    ('bad: #PolicyOutput & {abstain:true,action:"focus_left"}', 'bad'),
    ('bad: #PolicyOutput & {action:"terminal"}', 'bad'),
    ('architecture: status: "deployed"', 'status'),
    ('architecture: observed: launch: "rust"', 'launch'),
    ('architecture: baseline: migration: removeExistingExtension: true', 'removeExistingExtension'),
    ('architecture: control: transitions: ready: uncertain: "ready"', 'uncertain'),
    ('architecture: control: admission: rules: [{onFailure:"enqueue"}, ...]', 'onFailure'),
    ('architecture: extensions: steel: directCompositor: true', 'directCompositor'),
    ('architecture: extensions: conversion: handles: dbus: true', 'dbus'),
    ('architecture: intent: choices: [{reason:""}, ...]', 'reason'),
    ('architecture: delivery: edges: [{to:"missing"}, ...]', 'to'),
]


def check_negative():
    fragments = sorted(p.name for p in ROOT.glob("*.cue"))
    for src, field in INVALID:
        run = subprocess.run(
            ["cue", "vet", "-c", *fragments, "cue:", "-"], cwd=ROOT,
            input="package architecture\n" + src + "\n", text=True, capture_output=True
        )
        require(run.returncode == 1 and field in run.stderr,
                f"Unexpected result for {src}\n{run.stderr}")
    return len(INVALID)


if __name__ == "__main__":
    cue("vet", "-c", ".")
    architecture = json.loads(cue("export", ".", "-e", "architecture"))
    print("Verified reference cases", check_reference(architecture))
    print("Identical reconstructed Markdown bytes", check_document(architecture))
    print("Rejected contradictory overlays", check_negative())
