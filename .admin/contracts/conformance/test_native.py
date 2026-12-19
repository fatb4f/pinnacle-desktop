"""Audit and challenge a completed native capture without refreshing its clock."""

import copy
import hashlib
import json
import runpy
import shutil
import sys
import tempfile
from pathlib import Path

native = runpy.run_path(str(Path(__file__).with_name("native.py")))
require = native["require"]
encode = native["encode"]


def audit_build(spec, graph, binding):
    policy = spec["build"]
    exported = native["command"](
        "cue", "export", "./.admin/contracts/conformance/modules", "-e", "_native"
    )
    require(spec == json.loads(exported), "capture differs from CUE plan")
    require(
        binding["tree"] == native["command"]("git", "rev-parse", "HEAD^{tree}"),
        "wrong Git tree",
    )
    require(
        binding["closure"] == native["closure"](binding, spec, graph), "unbound build"
    )
    with tempfile.TemporaryDirectory() as target:
        env = native["cargo_env"](Path(target))
        for tool in ("python", "python3", "maturin"):
            require(
                shutil.which(tool, path=env["PATH"]) is None, "unexpected build tool"
            )
        require(
            not any(k.startswith(("PYTHON", "PYO3", "MATURIN")) for k in env),
            "binding env leaked",
        )
        require(graph == native["dependencies"](policy, env), "dependency graph drift")

        def reject(check, *args):
            try:
                native[check](*args)
            except ValueError:
                return
            raise AssertionError(f"{check} accepted {args}")

        for name in (
            "desktop-native",
            "pyo3",
            "pyo3-ffi",
            "pyo3_build_config",
            "maturin",
        ):
            reject("check_packages", policy, [{"name": name}])
        reject(
            "dependencies",
            dict(policy, manifest="crates/desktop-native/Cargo.toml"),
            env,
        )
        reject("dependencies", dict(policy, lock="sha256:" + "0" * 64), env)
        reject("check_abi", "NEEDED libpython3.15.so")
        reject("check_abi", "NEEDED libc.so.6\n UND PyObject_Call")
        reject("check_abi", "")


def challenge(spec, role, correlation, window, direct, logs):
    def observe(records, readback=direct, identity=correlation, interval=window):
        return native["observe"](spec, role, identity, interval, readback, records)

    def reject(name, *args, **kwargs):
        try:
            observe(*args, **kwargs)
        except ValueError:
            return
        raise AssertionError(f"accepted {role} {name}")

    row = observe(logs)
    require(row["detector"] == "pass" and row["dispatches"] == 0, role)
    signals = [item for item in logs if item[0] == "desktop.pinnacle"]
    [diagnostic] = [item for item in logs if item[0] == "pinnacle.conformance"]
    reject("missing observation", signals)
    reject("duplicate observation", [*logs, diagnostic])
    reject("misbound correlation", logs, identity="unrelated")
    reject("stale capture", logs, interval=(0, 1))
    reject("counter contradiction", logs, readback={**direct, "dispatches": 1})
    reject("missing calibration", [diagnostic, signals[0]])
    reject("reversed calibration", [diagnostic, *reversed(signals)])
    reject("unexpected dispatch", [diagnostic, signals[0], *signals])

    # Even when direct output and OTLP agree, the independent oracle must
    # detect a clamped control or a generic error in place of a range failure.
    key, bad = ("decoded", "null") if role == "control" else ("reason", "other")
    altered = copy.deepcopy(diagnostic)
    attribute = next(x for x in altered[1]["attributes"] if x["key"] == key)
    attribute["value"] = {"stringValue": bad}
    fault = None
    if role == "control":
        reject(
            "corrupt decoded event", [altered, *signals], readback={**direct, key: bad}
        )
    else:
        fault = observe([altered, *signals], readback={**direct, key: bad})
        require(fault["detector"] == "pass", "correct alert blamed the detector")
    wrong = copy.deepcopy(spec)
    wrong["expected"][role]["dispatches"] = 1
    check = native["observe"](wrong, role, correlation, window, direct, logs)
    require(check["detector"] == "fail", "oracle disagreement missed")
    return row, fault


def audit(out):
    def read(name):
        return json.loads((out / name).read_bytes(), object_pairs_hook=native["unique"])

    hashes = read("digests.json")
    actual = {
        str(p.relative_to(out)): native["file_digest"](p)
        for p in out.rglob("*")
        if p.is_file() and p != out / "digests.json"
    }
    require(actual == hashes, "capture files changed")
    spec, plan, review = read("spec.json"), read("plan.json"), read("review.json")
    binding = plan["target"]
    native["verify_checkout"](binding["head"], binding["base"])
    audit_build(spec, read("build.json"), binding)
    require(binding["toolchain"] == hashes["tools.json"], "toolchain drift")
    require(
        plan == {k: review[k] if k != "observations" else [] for k in plan},
        "plan drift",
    )
    rows = []
    for role in ("control", "probe"):
        correlation = hashlib.sha256(
            encode([binding, role, spec["inputs"][role]]).encode()
        ).hexdigest()
        require(plan["correlations"][role] == correlation, "wrong binding")
        row, fault = challenge(
            spec,
            role,
            correlation,
            read(f"{role}/window.json"),
            read(f"{role}/stdout.json"),
            list(native["records"](out / role / "otlp.jsonl")),
        )
        rows.append(dict(row, binding=binding))
        if fault:
            bad_review = dict(
                review, observations=[rows[0], dict(fault, binding=binding)]
            )
            result = native["evaluate"](bad_review)
            require(
                result["behavior"] == "fail"
                and result["detector"] == "pass"
                and result["violations"] == ["probe-reason"],
                "wrong fault attribution",
            )
    require(review["observations"] == rows, "normalized evidence drift")
    verdict = native["evaluate"](review)
    require(
        verdict == read("verdict.json")
        and verdict["verdict"] == "pass"
        and verdict["promotion"] == "hold"
        and verdict["authorized"] is False,
        "unexpected historical verdict",
    )
    print(
        "Verified build isolation, both captures and 20 observation variants. Historical replay only."
    )


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
