"""Offline conformance checks for #6. No Collector, desktop or GitHub writes."""
from copy import deepcopy
import json
import subprocess

from check_controller import check_controller, export
from check_coverage import check as check_coverage
from project import ROOT, project

REPO = ROOT.parents[2]
DIGEST = "sha256:" + "a" * 64
ARTIFACT = "sha256:" + "b" * 64


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reject(expression, diagnostic, **inputs):
    run = subprocess.run(["cue", "export", ".", "json:", "-", "-e", expression],
                         cwd=ROOT, text=True, input=json.dumps(inputs), capture_output=True)
    require(run.returncode == 1 and diagnostic in run.stderr and "panic:" not in run.stderr,
            f"Expected {diagnostic} for {expression}, got {run.stderr or run.stdout[:120]}")


def reconstruction(plan):
    snapshot = json.dumps({"snapshot": plan}, sort_keys=True).encode()
    document = subprocess.check_output(
        ["cue", "export", "modules/render.cue", "json:", "-", "-e", "#Render(snapshot)",
         "--out", "text"], cwd=ROOT, input=snapshot)
    require(document == (ROOT / "README.md").read_bytes(), "Isolated reconstruction drift")
    body = document.decode()
    require(plan["reference"] == export("evaluation"), "Reference cases drifted")
    for case in plan["reference"]["cases"]:
        for hit in case["result"]["findings"]:
            require(f"#{hit['umbrella']} {hit['mode']}" in body, "Routing example lost")
    src = plan["source"]
    require([src[k] for k in ("issue", "parent", "desktop", "controller")] == [6, 4, 5, 2],
            "Issue routing changed")
    require(plan["status"] == "proposed" and plan["profile"] == "arch-wayland-pinnacle"
            and not plan["replay"]["publish"] and not plan["replay"]["retainRaw"],
            "Profile or authority changed")
    require({a["tool"] for a in plan["adapters"]} == {
        "Hypothesis", "Rust proptest", "Weaver live-check", "Isolated OTLP receiver",
        "Shuttle", "telemetrygen", "Nested Pinnacle"}, "Missing adapter")
    for row in plan["scenarios"]:
        for word in [row["id"], row["when"], row["check"], *row["cases"], *row["cases"].values()]:
            require(word in body, f"Lost scenario field {word}")
    for name in ("findings", "replay", "qualification"):
        for rule in plan[name]["rules"]:
            require(rule in body, f"Lost {name} rule")
    for item in [*plan["acceptance"], *plan["coverage"]["accounting"],
                 *(a["purpose"] for a in plan["adapters"]), *plan["strategy"]["execution"]]:
        require(item in body, "Lost a decision or acceptance criterion")
    for edge in plan["coverage"]["transitions"]:
        require("| " + edge.replace(":", " | ") + " |" in body, f"Lost transition {edge}")
    require(plan["package"]["catalog"] == export("contract.owners"), "Fragment owner drift")
    reject('#Advance("ready", "verified")', "undefined field")
    print(f"Reconstructed {len(document)} Markdown bytes from sorted JSON")


def signals(plan):
    # Check against the actual opt-in wire inventory and generated files.
    def render(expression, output):
        return subprocess.check_output(
            ["cue", "export", "src/cue/policy.cue", "src/cue/render.cue",
             "generated/wire.json", "-e", expression, "--out", output], cwd=REPO)

    spec = plan["signals"]
    require(sorted(json.loads(render("signals", "json")).values()) == sorted(spec["names"]),
            "Window signal policy changed")
    for path in spec["projections"]:
        expected = render(f'plan.create."{path}".contents', "text")
        require(expected == (REPO / path).read_bytes(), f"Stale projection {path}")
    pair = plan["fixture"]["pair"]
    control, injected = pair["control"], pair["injected"]
    for changes, wanted in [({}, "blind-spot"), (dict(frame="updated"), "inconclusive"),
                            (dict(markerInBuffer=False), "inconclusive"),
                            (dict(events=[]), "inconclusive"),
                            (dict(events=["window.created"]), "different-events")]:
        actual = export("#Compare(a, b)", a=control, b=injected | changes)
        require(actual == wanted, f"Unexpected comparison {actual}")
    reject("#Compare(a, b)", "events", a=control, b=injected | {"events": ["window.title"]})


def observations(plan):
    def observe(invariant, fault, actual, detector="quiet", capture="corroborates"):
        return dict(invariant=invariant, fault=fault, actual=actual, detector=detector, capture=capture)

    # Authored independently of the proposed case -> expectation table.
    cases = {
        "focus-confirmed": {"healthy": "applied"},
        "target-revalidated": {"target-lost": "noop", "stale-epoch": "denied",
                               "lock-changed": "denied", "lock-unknown": "denied"},
        "at-most-once": {"concurrent": "serialized", "ambiguous-readback": "reconciled"},
        "control-responsive": {"collector-outage": "responsive", "telemetry-queue-full": "drop-counted",
                               "shutdown": "stopped"},
        "stream-recovery": {"disconnect": "reconciled"},
        "policy-rollback": {"invalid-reload": "preserved"},
        "evidence-integrity": {"missing": "gap-reported", "duplicate": "deduplicated",
                               "delayed": "accounted", "reordered": "accounted"},
        "metadata-only": {"forbidden-attribute": "redacted"},
        "frame-presented": {"healthy": "presented", "presentation-stall": "stalled"},
    }
    require({r["id"]: r["cases"] for r in plan["scenarios"]} == cases, "Scenario drift")
    controls = [observe(key, fault, outcome, "alert" if outcome in {"gap-reported", "stalled"}
                        else "quiet") for key, values in cases.items() for fault, outcome in values.items()]
    responses = export("[for o in examples {#Classify(o)}]", examples=controls)
    for given, result in zip(controls, responses, strict=True):
        require(result == dict(expected=given["actual"], disposition="pass", findings=[]),
                f"Incorrect fault response {given}, {result}")
    good = controls[0]
    wrong = good | dict(actual="wrong-target")
    stalled = controls[-1]
    trials = [
        (wrong, [(5, "unexpected-wrong-target"), (4, "miss")]),
        (wrong | dict(detector="alert"), [(5, "unexpected-wrong-target")]),
        (good | dict(detector="alert"), [(4, "false-positive")]),
        (wrong | dict(capture="lost"), [(4, "loss")]),
        (wrong | dict(capture="contradicts"), [(4, "contradiction")]),
        (stalled | dict(capture="indistinguishable", detector="quiet"), [(4, "blind-spot")]),
        (stalled | dict(detector="quiet"), [(4, "miss")]),
        (observe("metadata-only", "forbidden-attribute", "disclosed", "alert"),
         [(4, "unexpected-disclosed")]),
        (stalled | dict(actual="presented"), []),
        *((wrong | {key: "unavailable"}, []) for key in ("actual", "capture", "detector")),
    ]
    for sample, expected in trials:
        result = export("#Classify(o)", o=sample)
        routes = [(f["umbrella"], f["mode"]) for f in result["findings"]]
        require(routes == expected and result["disposition"] == ("finding" if routes else "inconclusive"),
                f"Incorrect classification {sample}, {result}")
    for key, value in [("fault", "disconnect"), ("actual", "disclosed"), ("title", "private")]:
        reject("#Classify(o)", key, o=good | {key: value})
    print(f"Verified {len(cases)} invariants, {len(controls)} expected responses and {len(trials)} diagnostic cases")
    return wrong, good


def replay(wrong, good):
    trial = dict(cleanStart=True, observation=wrong)
    recipe = dict(stage="replay", minimized=True, version=1, scope="offline",
                  contractDigest=DIGEST, artifactDigest=ARTIFACT, evidenceRefs=[DIGEST],
                  actions=["focus_left", "readback"], faultStep=0, original=wrong,
                  attempts=[trial] * 3, schedule=[0, 1])
    candidates = export("#Candidates(batch)", batch=[recipe, recipe])
    require([item["finding"]["fingerprint"] for item in candidates] == [
        "controller/focus-confirmed/unexpected-wrong-target", "detector/focus-confirmed/miss"],
        "Candidate key mismatch or duplicate")
    require(all(item["review"] == "reproduced" and item["matched"] == item["attempted"] == 3
                and not item["publish"] for item in candidates), "Replay count mismatch")
    require(DIGEST not in json.dumps(candidates) and ARTIFACT not in json.dumps(candidates),
            "Private evidence escaped")
    mixed = recipe | dict(attempts=[trial, trial, trial | dict(observation=good)])
    require(all(r["review"] == "intermittent" and r["matched"] == 2
                for r in export("#Candidates(batch)", batch=[mixed])), "Lost intermittent result")
    def reject_recipe(invalid, field):
        # The schema reports a precise path. A projected call must also
        # reject the input even if the selected result omits that path.
        run = subprocess.run(["cue", "vet", "-c", ".", "-d", "#Replay", "json:", "-"],
                             cwd=ROOT, text=True, input=json.dumps(invalid), capture_output=True)
        require(run.returncode == 1 and field in run.stderr and "panic:" not in run.stderr,
                f"Expected rejection at {field}, got {run.stderr}")
        reject("#Candidates(batch)", "encoding/json.", batch=[invalid])

    for key, bad in [("stage", "shrink"), ("minimized", False), ("actions", ["shell"]),
                     ("faultStep", 2), ("contractDigest", "bad"), ("rawText", "private"),
                     ("evidenceRefs", ["secret"]), ("schedule", [-1])]:
        reject_recipe(recipe | {key: bad}, key)
    for delta, error in [({"cleanStart": False}, "cleanStart"), ({"secret": "x"}, "secret"),
                         ({"observation": good | {"fault": "disconnect"}}, "fault")]:
        reject_recipe(recipe | dict(attempts=[trial | delta]), error)
    for key in ("stage", "contractDigest", "faultStep"):
        reject("#Candidates(batch)", "required", batch=[{k: v for k, v in recipe.items() if k != key}])
    reject("#Candidates(batch)", "required", batch=[recipe | dict(attempts=[dict(observation=wrong)])])
    print("Verified synthetic replay, deduplication and privacy boundaries")


def qualification(plan):
    policy = plan["qualification"]["policy"]
    require(policy["checks"] == ["controller-model", "projection-parity", "independent-readback",
                                "signal-conformance", "detection", "replay", "candidate-safety", "coverage"],
            "Review changes to qualification checks")
    measured = dict(contractDigest=DIGEST, artifactDigest=ARTIFACT)
    target = dict(packageName="testing", symbol="#Classify", runId="offline", **measured)
    spans = [dict(binding=target, check=key, traceId="1"*32, spanId=f"{i:016x}",
                  startNs=500_000_000_000, endNs=501_000_000_000, status=1, passed=True)
             for i, key in enumerate(policy["checks"], 1)]
    review = dict(target=target, measured=measured, spans=spans, nowNs=502_000_000_000)
    q = dict(stage="qualification", source="trusted-job", review=review)
    result = export("#Qualify(q)", q=q)
    require(result["decision"] == "eligible" and result["policy"] == policy,
            "Complete synthetic gate failed")
    for updates, reason in [
        (dict(spans=spans[1:]), "missing:controller-model"),
        (dict(spans=spans + spans[:1]), "duplicate-check"),
        (dict(spans=[spans[0] | {"passed": False}, *spans[1:]]), "failed:controller-model"),
        (dict(spans=spans + [spans[0] | {"check": "other"}]), "unexpected:other"),
        (dict(nowNs=spans[0]["startNs"] + policy["maxAgeSeconds"] * 10**9 + 1), "stale:controller-model"),
        (dict(target=target | {"runId": "other"}), "wrong-binding:controller-model"),
        (dict(measured=measured | {"artifactDigest": DIGEST}), "artifact-drift"),
    ]:
        result = export("#Qualify(q)", q=q | dict(review=review | updates))
        require(result["decision"] == "hold" and reason in result["reasons"], reason)
    for field, value in [("stage", "replay"), ("source", "otlp")]:
        reject("#Qualify(q).decision", field, q=q | {field: value})
        reject("#Qualify(q).decision", "required", q={k: v for k, v in q.items() if k != field})
    missing = deepcopy(q)
    del missing["review"]["target"]["symbol"]
    reject("#Qualify(q).decision", "required", q=missing)
    print("Verified qualification with synthetic summaries and rejected invalid evidence")


if __name__ == "__main__":
    project()
    model = export("testing")
    reconstruction(model)
    signals(model)
    replay(*observations(model))
    qualification(model)
    check_coverage()
    print("Verified calibration and coverage boundaries")
    print("Controller simulation", check_controller())
