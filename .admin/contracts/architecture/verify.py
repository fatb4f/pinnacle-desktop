"""Check the proposal model, the rendered document and rejected changes offline."""

from copy import deepcopy
from itertools import product
import hashlib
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
    for domain in model["pinnacle"]["domains"]:
        require(domain["rule"] in body and domain["source"] in body, domain["id"])
    for rating in model["client"]["assessment"]["ratings"]:
        require(f"| {rating['criterion']} | {rating['rust']} | {rating['lua']} |" in body,
                "Missing design assessment")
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


def check_pinnacle(model):
    pin = model["pinnacle"]
    preview = pin["preview"]
    required = {"session", "input", "focus", "ipc", "binds.groups", "binds.layers",
                "binds.keys", "windows.navigation", "processes"}
    require(len(pin["domains"]) == 9 and {d["id"] for d in pin["domains"]} == required,
            "Pinnacle scope changed")
    require(len(preview["actions"]) == 27 and len(preview["bindings"]) == 29,
            "Audit fixture vocabulary changed")
    require({b["action"] for b in preview["bindings"].values()} == set(preview["actions"]),
            "Unbound capability or unknown action")
    require(preview["modal"]["transitions"] == [
        {"from": "default", "binding": "enter_nav", "to": "navigate"},
        {"from": "navigate", "binding": "exit_nav", "to": "default"},
    ], "Lost independent modal transitions")
    require(pin["audit"]["revision"] == pin["compatibility"]["reviewedRevision"]
            and not pin["compatibility"]["qualified"] and not preview["activate"],
            "Historical example was promoted without qualification")
    # Golden fingerprint of the archived runtime.json, normalizing each
    # binding by lifting trigger.kind and trigger.code into the binding.
    fields = ("actions", "processes", "groups", "layers", "bindings")
    fixture = json.dumps({k: preview[k] for k in fields}, sort_keys=True, separators=(",", ":"))
    expected = "f2c8b53df7766790f4568c3979debf9b12ace015924df53051f03ecf936c8846"
    require(hashlib.sha256(fixture.encode()).hexdigest() == expected,
            "Archived Pinnacle example drifted")
    # Compare the six-position overlap rule with sets of physical key states.
    tokens = ("required", "forbidden", "ignored")
    masks = list(product(tokens, repeat=6))
    physical = list(product((False, True), repeat=6))
    states = [sum(1 << n for n, keys in enumerate(physical)
                  if all(v == "ignored" or (v == "required") == k
                         for v, k in zip(mask, keys))) for mask in masks]
    for i, first in enumerate(masks):
        for j, second in enumerate(masks):
            overlap = all(a == b or "ignored" in (a, b) for a, b in zip(first, second))
            require(overlap == bool(states[i] & states[j]), "Modifier overlap mismatch")
    return len(masks) ** 2


def preview_mutations(model):
    # Let CUE derive the FSM again from each mutated input.
    sample = deepcopy(model["pinnacle"]["preview"])
    del sample["modal"]
    for name, error in [
        ("release", "_collisions"), ("ignored", "_collisions"),
        ("unknown", "missing_action"), ("no_group", "missing_group"),
        ("no_exit", "_exit"), ("no_entry", "_entry"),
        ("no_quit", "_layers.default.quit"), ("no_reload", "_layers.navigate.reload"),
        ("bad_owner", "_links.terminal.owner"), ("locked", "locked"),
    ]:
        test = deepcopy(sample)
        binds = test["bindings"]
        if name in ("release", "ignored"):
            duplicate = deepcopy(binds["terminal"])
            if name == "release":
                duplicate["edge"] = "release"
            else:
                duplicate["mods"]["super"] = "ignored"
            binds["other"] = duplicate
        elif name == "unknown":
            binds["terminal"]["action"] = "missing_action"
        elif name == "no_group":
            binds["terminal"]["group"] = "missing_group"
        elif name == "no_exit":
            binds["exit_nav"]["action"] = "close"
        elif name == "no_entry":
            binds["enter_nav"]["action"] = "close"
        elif name == "no_quit":
            del binds["quit_default"]
        elif name == "no_reload":
            del binds["reload_navigate"]
        elif name == "bad_owner":
            test["processes"]["terminal"] = test["processes"]["panel"]
        elif name == "locked":
            binds["close"]["locked"] = True
        yield "trial: #Preview & " + json.dumps(test), error


def check_negative(model):
    invalid = INVALID + list(preview_mutations(model))
    fragments = sorted(p.name for p in ROOT.glob("*.cue"))
    for src, field in invalid:
        run = subprocess.run(
            ["cue", "vet", "-c", *fragments, "cue:", "-"], cwd=ROOT,
            input="package architecture\n" + src + "\n", text=True, capture_output=True
        )
        require(run.returncode == 1 and field in run.stderr,
                f"Unexpected result for {field} in {src[:90]}\n{run.stderr}")
    return len(invalid)


if __name__ == "__main__":
    cue("vet", "-c", ".")
    architecture = json.loads(cue("export", ".", "-e", "architecture"))
    print("Verified reference cases", check_reference(architecture))
    print("Identical reconstructed Markdown bytes", check_document(architecture))
    print("Modifier pairs checked", check_pinnacle(architecture))
    print("Rejected contradictory inputs", check_negative(architecture))
