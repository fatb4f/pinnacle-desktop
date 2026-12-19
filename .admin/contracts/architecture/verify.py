"""Check the proposal model, the rendered document and rejected changes offline."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
from copy import deepcopy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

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
    require(ref["counts"] == {"mappings": 4, "dispatch": 16, "execution": 20,
                              "policyChecks": 4, "parity": 5},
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


def check_artifacts(model):
    artifacts = json.loads(cue("export", ".", "-e", "artifacts"))
    require(set(artifacts) == {"desktop.py", "domain.rs", "org.host.Desktop.xml",
                               "reference.json", "bindings.json", "service-inputs.json"},
            "Review the offline artifact inventory")
    # Reconstruct using only the renderer fragments and the public data.
    snapshot = json.dumps({"architecture": model}, sort_keys=True).encode()
    rebuilt = json.loads(cue("export", "artifacts.cue", "rust.cue", "python.cue",
                             "json:", "-", "-e", "artifacts", data=snapshot))
    for name, content in artifacts.items():
        if name.endswith(".json"):
            require(json.loads(content) == json.loads(rebuilt[name]), f"Drift in {name}")
        else:
            require(content == rebuilt[name], f"Drift in {name}")
    require(json.loads(artifacts["reference.json"]) == model["verification"]["reference"],
            "Reference fixture drift")
    bindings = model["pinnacle"]["preview"]["bindings"]
    rows = [[key, b["layer"], b["group"], b["description"]] for key, b in sorted(bindings.items())]
    require(json.loads(artifacts["bindings.json"]) == rows, "Binding projection drift")
    services = json.loads(artifacts["service-inputs.json"])
    require(services["activate"] is False and services["systemd"]["scope"] == "user"
            and set(services["systemd"]["units"]) == {"panel", "notifications"}
            and services["launcher"] == model["client"]["deployment"]["command"],
            "Unexpected service owner or activation")
    policy = services["telemetry"]["policy"]
    require(policy["attributes"] == ["action_id", "result", "layer", "duration_ms"]
            and policy["onOverflow"] == "drop-and-count" and not policy["authority"],
            "Telemetry privacy or backpressure changed")
    return artifacts


# A failure must identify the changed field. Syntax and import errors do not count.
INVALID = [
    ('architecture: baseline: requires: pyo3: true', 'pyo3'),
    ('architecture: baseline: requires: maturin: true', 'maturin'),
    ('architecture: baseline: requires: steel: true', 'steel'),
    ('architecture: projections: bus: eval: true', 'eval'),
    ('architecture: projections: bus: methods: DispatchAction: reuseWithinOwner: true', 'reuseWithinOwner'),
    ('architecture: projections: bus: allow: ["quit"]', 'allow'),
    ('architecture: control: liveDispatchEnabled: true', 'liveDispatchEnabled'),
    ('architecture: baseline: telemetry: retainTitle: true', 'retainTitle'),
    ('bad: #DispatchRequest & {action_id:"quit"}', 'action_id'),
    ('bad: #DispatchRequest & {action_id:"focus_left", authorized:true}', 'authorized'),
    ('bad: #DispatchRequest & {action_id:"focus_left", target:42}', 'target'),
    ('bad: #Accepted & {ticket:0}', 'ticket'),
    ('bad: #Request & {owner:0}', 'owner'),
    ('bad: #Request & {target:0}', 'target'),
    ('evaluation: execution: newTarget: result: attempts: 1', 'attempts'),
    ('evaluation: execution: newOwner: result: attempts: 1', 'attempts'),
    ('bad: #DispatchReceipt & {ticket:18446744073709551616}', 'ticket'),
    ('bad: #DispatchReceipt & {ticket:0}', 'ticket'),
    ('bad: #Completion & {ticket:0, action_id:"focus_left", outcome:"applied"}', 'ticket'),
    ('bad: #Completion & {ticket:1, action_id:"focus_left", outcome:"queued"}', 'outcome'),
    ('evaluation: execution: newSession: result: attempts: 1', 'attempts'),
    ('evaluation: execution: substituted: result: completion: action_id: "focus_right"', 'action_id'),
    ('evaluation: execution: mismatch: result: phase: "ready"', 'phase'),
    ('evaluation: execution: unknownRead: result: replay: true', 'replay'),
    ('evaluation: execution: fullNow: result: completion: outcome: "denied"', 'outcome'),
    ('evaluation: policyParity: wrongResult: "candidate"', 'wrongResult'),
    ('evaluation: policyParity: lostTarget: "candidate"', 'lostTarget'),
    ('architecture: pinnacle: compatibility: qualified: true', 'qualified'),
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
            ["cue", "vet", "-c", *fragments, "cue:", "-"], check=False, cwd=ROOT,
            input="package architecture\n" + src + "\n", text=True, capture_output=True
        )
        require(run.returncode == 1 and field in run.stderr,
                f"Unexpected result for {field} in {src[:90]}\n{run.stderr}")
    return len(invalid)


# Scratch test crate only. The desktop's Rust probe, Python environment and
# package manifests are never modified or used as build directories.
TEST_CRATE = """\
[package]
name = "controller-conformance"
version = "0.0.0"
edition = "2021"
publish = false
[lib]
path = "domain.rs"
[dependencies]
serde = { version = "=1.0.230", features = ["derive"] }
serde_json = "=1.0.157"
zvariant = "=5.15.1"
"""


def check_adapters(artifacts, architecture, args):
    with TemporaryDirectory(prefix="controller-") as directory:
        work = Path(directory)
        for name, text in artifacts.items():
            (work / name).write_text(text)
        (work / "Cargo.toml").write_text(TEST_CRATE)
        (work / "tests").mkdir()
        shutil.copyfile(ROOT / "tests/controller.rs", work / "tests/controller.rs")
        shutil.copyfile(ROOT / "tests/client.py", work / "client.py")
        env = dict(os.environ, UV_PROJECT_ENVIRONMENT=str(work / "venv"),
                   CARGO_TARGET_DIR=str(work / "target"))

        def run(*cmd):
            subprocess.run(cmd, cwd=work, env=env, check=True)

        offline = [] if args.fetch else ["--offline"]
        run("uv", "sync", "--frozen", "--project", ROOT.parents[2], "--python", "3.12",
            "--link-mode", "copy", *offline)
        run("cargo", "generate-lockfile", *offline)
        if args.fetch:
            run("cargo", "fetch", "--locked")
        print("Scratch Cargo.lock SHA-256", hashlib.sha256((work / "Cargo.lock").read_bytes()).hexdigest())
        python = work / "venv/bin/python"
        run(python, "-B", "client.py")
        run("cargo", "test", "--offline", "--locked")
        if args.sources:
            pins = architecture["pinnacle"]["compatibility"]["wire"]
            (work / "pins.json").write_text(json.dumps(pins))
            run(python, "-IB", ROOT / "tests/pins.py", *(p.resolve() for p in args.sources))
        else:
            print("Upstream descriptor comparison skipped (supply --sources RELEASE AUDIT)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapters", action="store_true", help="exercise the generated Rust and Python offline")
    parser.add_argument("--fetch", action="store_true", help="allow dependency downloads before adapter tests")
    parser.add_argument("--sources", nargs=2, type=Path, metavar=("RELEASE", "AUDIT"),
                        help="also compare two unpacked Pinnacle source trees")
    args = parser.parse_args()
    if (args.fetch or args.sources) and not args.adapters:
        parser.error("--fetch and --sources require --adapters")
    require(
        re.fullmatch(rb"cue version v0\.18\.\d+", cue("version").splitlines()[0]),
        "Use CUE v0.18.*",
    )
    cue("vet", "-c", ".")
    architecture = json.loads(cue("export", ".", "-e", "architecture"))
    print("Verified reference cases", check_reference(architecture))
    print("Identical reconstructed Markdown bytes", check_document(architecture))
    artifacts = check_artifacts(architecture)
    print("Reconstructed offline artifacts", len(artifacts))
    print("Modifier pairs checked", check_pinnacle(architecture))
    print("Rejected contradictory inputs", check_negative(architecture))
    if args.adapters:
        check_adapters(artifacts, architecture, args)
    else:
        print("Adapter checks skipped (supply --adapters)")
