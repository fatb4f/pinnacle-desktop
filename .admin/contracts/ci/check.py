"""Issue 22. Validate the CI catalog and exercise synthetic evidence only."""

import argparse
import json
import re
import subprocess
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parent
NOW = 1_800_000_000_000_000_000
BASELINE = {"cue-vet", "projection-consistency", "ownership"}
BUILD = {"binary-integrity", "descriptor-compatibility"}
NESTED = {"backend-window", "window-lifecycle", "collector-drain"}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def cue(*args, source=None):
    return subprocess.run(
        ["cue", *args],
        cwd=ROOT,
        input=source,
        text=True,
        capture_output=True,
        check=False,
    )


def export(source, expression, *, invalid=False):
    result = cue(
        "export",
        ".",
        "-l",
        '"fixture"',
        "json:",
        "-",
        "-e",
        expression,
        source=json.dumps(source),
    )
    if invalid:
        require(result.returncode == 1 and result.stderr, "invalid plan accepted")
        return None
    require(not result.returncode, result.stderr[:1200])
    return json.loads(result.stdout)


def sample(unit, profile, extra):
    request = {
        "topic": "architecture",
        "unit": unit,
        "profile": profile,
        "checks": ["ownership", "focus"],
    }
    candidate = {
        "request": request,
        "head": "a" * 40,
        "base": "b" * 40,
        "tree": "c" * 40,
        "contractDigest": "sha256:" + "d" * 64,
        "artifactDigest": "sha256:" + "e" * 64,
        "toolchainDigest": "sha256:" + "f" * 64,
        "run": 23,
        "attempt": 1,
    }
    expected = sorted(BASELINE | {"focus"} | extra)
    plan = export(request, "#CIProfile(fixture)")
    require(plan["checks"] == expected and plan["decision"] == "hold", "plan drift")
    require(
        plan["scope"] == ("proposal" if unit == "main" else "fragment"), "scope drift"
    )
    # Independently derive the ordered binding as a runner would.
    parts = [
        "pinnacle.ci/v1",
        "architecture",
        unit,
        profile,
        expected,
        3600,
        candidate["head"],
        candidate["base"],
        candidate["tree"],
        candidate["contractDigest"],
        candidate["artifactDigest"],
        candidate["toolchainDigest"],
        23,
        1,
    ]
    measured = {k: candidate[k] for k in ("contractDigest", "artifactDigest")}
    binding = {
        **measured,
        "packageName": "ci",
        "symbol": "#Evaluate",
        "runId": sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest(),
    }
    require(binding == export(candidate, "#Bind(fixture)"), "runner binding mismatch")
    spans = [
        {
            "binding": binding,
            "check": check,
            "traceId": "1" * 32,
            "spanId": f"{index:016x}",
            "startNs": NOW - 100,
            "endNs": NOW,
            "status": 1,
            "passed": True,
        }
        for index, check in enumerate(expected, 1)
    ]
    return {
        "candidate": candidate,
        "observed": {"measured": measured, "spans": spans},
        "now": NOW,
    }


def tests():
    rows = []

    def add(data, reason=""):
        rows.append({"input": deepcopy(data), "reason": reason})

    add(sample("main", "offline", {"fragment-inventory", "combined-conformance"}))
    add(sample("build", "compositor", BUILD))
    base = sample("runtime", "nested", BUILD | NESTED)
    add(base)
    for name, changed in {
        "head": "7" * 40,
        "base": "6" * 40,
        "tree": "5" * 40,
        "toolchainDigest": "sha256:" + "4" * 64,
        "attempt": 2,
        "run": 24,
    }.items():
        item = deepcopy(base)
        item["candidate"][name] = changed
        add(item, "wrong-binding:")
    for name, changed in {
        "unit": "adapter",
        "topic": "testing",
        "profile": "offline",
    }.items():
        item = deepcopy(base)
        item["candidate"]["request"][name] = changed
        add(item, "wrong-binding:")
    for name, expected in (
        ("contractDigest", "contract-drift"),
        ("artifactDigest", "artifact-drift"),
    ):
        item = deepcopy(base)
        item["observed"]["measured"][name] = "sha256:" + "9" * 64
        add(item, expected)
    for field, value, expected in (
        ("startNs", NOW - 3600 * 10**9 - 1, "stale:"),
        ("endNs", NOW + 1, "invalid-time:"),
        ("passed", False, "failed:"),
        ("status", 0, "failed:"),
        ("check", "unrequested", "unexpected:"),
        ("spanId", "0000000000000002", "duplicate-span"),
    ):
        item = deepcopy(base)
        item["observed"]["spans"][0][field] = value
        add(item, expected)
    item = deepcopy(base)
    item["observed"]["spans"].append(item["observed"]["spans"][0])
    add(item, "duplicate-check")
    item["observed"]["spans"] = []
    add(item, "missing:window-lifecycle")
    results = export(
        [r["input"] for r in rows],
        "[for f in fixture {#Evaluate(f.candidate,f.observed,f.now)}]",
    )
    for case, result in zip(rows, results, strict=True):
        reason = case["reason"]
        require(
            result["decision"] == ("hold" if reason else "eligible"),
            reason or "positive case",
        )
        if reason:
            require(
                any(r.startswith(reason) for r in result["gate"]["reasons"]), reason
            )
        require(
            result["advisory"]
            and not result["mergeAuthorized"]
            and not result["deploymentAuthorized"],
            "unexpected privilege",
        )
    invalid = [
        {"checks": []},
        {"checks": ["a", "a"]},
        {"unit": "../a"},
        {"profile": "production"},
        {"decision": "eligible"},
    ]
    for change in invalid:
        export(
            base["candidate"]["request"] | change, "#CIProfile(fixture)", invalid=True
        )
    print(
        f"CI profiles: 3 eligible, {len(rows) - 3} held, {len(invalid)} invalid. Synthetic only."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="Regenerate the CI entrypoint"
    )
    args = parser.parse_args()
    require(
        re.fullmatch(r"cue version v0\.18\.\d+", cue("version").stdout.splitlines()[0]),
        "Use CUE v0.18.*",
    )
    result = cue("vet", "-c", "./modules")
    require(not result.returncode, result.stderr)
    run_path(str(ROOT.parent / "template/scripts/project.py"))["project"](
        ROOT, args.write
    )
    result = cue("vet", "-c", ".")
    require(not result.returncode, result.stderr)
    tests()


if __name__ == "__main__":
    main()
