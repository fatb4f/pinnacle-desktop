"""Check public projection and synthetic worker cycles. No client or Git access."""

import hashlib
import json
import runpy
import subprocess
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "template/scripts/project.py"


def fixture(client="cli", worker="locale-host", controller="direct", attempt=1):
    route = {"client": client, "controller": controller, "worker": worker}
    pins = {
        "run": "example",
        "attempt": attempt,
        "route": route,
        "base": "a" * 40,
        "head": "b" * 40,
        "tree": "c" * 40,
        "recovery": {"ref": "refs/heads/recovery/example", "commit": "b" * 40},
        "workerRevision": "d" * 40,
        "profileDigest": "sha256:" + "5" * 64,
        "prerequisiteDigest": "sha256:" + "6" * 64,
        "adapterDigest": "sha256:d632d59ae784894d45b2d0f2bfef4514e267a7bebf80304bd2bc02173fffb759",
        "previousResult": "none" if attempt == 1 else "sha256:" + "1" * 64,
        "toolchain": "sha256:" + "2" * 64,
        "contractDigest": "sha256:" + "3" * 64,
        "artifactDigest": "sha256:" + "4" * 64,
    }
    identity = [
        pins["run"],
        pins["attempt"],
        *route.values(),
        pins["base"],
        pins["head"],
        pins["tree"],
        *pins["recovery"].values(),
        pins["workerRevision"],
        pins["adapterDigest"],
        pins["toolchain"],
        pins["contractDigest"],
        pins["artifactDigest"],
        pins["previousResult"],
        pins["profileDigest"],
        pins["prerequisiteDigest"],
    ]
    run_id = hashlib.sha256(
        json.dumps(identity, separators=(",", ":")).encode()
    ).hexdigest()
    target = {
        "packageName": "codex",
        "symbol": "#Evaluate",
        "runId": run_id,
        "contractDigest": pins["contractDigest"],
        "artifactDigest": pins["artifactDigest"],
    }
    rows = []
    for stage, (role, checks) in enumerate(
        [
            ("implementer", ["implementation"]),
            ("verifier", ["verification", "plugin", "subagent", "sdk"]),
            ("reviewer", ["review"]),
            ("integrator", ["integration"]),
        ],
        1,
    ):
        for check in checks:
            span = {
                "binding": target.copy(),
                "check": check,
                "traceId": "1" * 32,
                "spanId": f"{len(rows) + 1:016x}",
                "startNs": stage * 10,
                "endNs": stage * 10 + 5,
                "status": 1,
                "passed": True,
            }
            rows.append(
                {
                    "role": f"pinnacle_{role}",
                    "actorDigest": "sha256:" + str(stage) * 64,
                    "route": route.copy(),
                    "span": span,
                }
            )
    return {
        "plan": pins,
        "readback": deepcopy(pins),
        "activeProfile": {"worker": worker, "digest": pins["profileDigest"]},
        "observations": rows,
        "nowNs": 50,
        "checkout": {
            "clean": True,
            "locked": True,
            "ancestryVerified": True,
            "recoveryVerified": True,
        },
        "claim": {
            "run": "example",
            "attempt": attempt,
            "runId": run_id,
            "store": "shared-durable",
            "reservation": "atomic-before-dispatch",
            "state": "completed",
            "previous": "none" if attempt == 1 else "reconciled",
        },
        "plugin": {
            "name": "pinnacle-host",
            "version": "0.1.0",
            "command": "cycle",
            "source": "trusted-external-install",
            "installedDigest": pins["artifactDigest"],
            "dispatch": "explicit",
            "automaticPublication": False,
            "automaticDeletion": False,
        },
        "sdk": {
            "dependency": "openai-codex==0.178.0",
            "lockedEnvironment": True,
            "thread": "fresh-ephemeral",
            "checkout": "locked-test",
            "sandbox": "read-only",
            "approval": "never",
            "writeConnectors": False,
            "fallback": False,
            "completed": True,
        },
    }


def check(case, cycle, expected):
    source = f"""@experiment(functions)
package probe
import worker "example.org/desktop/.admin/contracts/codex"
result: worker.#Evaluate({json.dumps(cycle)})
"""
    run = subprocess.run(
        ["cue", "export", "-", "-e", "result"],
        cwd=HERE,
        input=source,
        capture_output=True,
        text=True,
        check=False,
    )
    if run.returncode:
        if expected == "invalid" and run.returncode == 1:
            return
        raise ValueError(f"{case}: {run.stderr}")
    result = json.loads(run.stdout)
    if (
        result["offline"] != expected
        or result["promotion"] != "hold"
        or result["authorized"] is not False
        or bool(result["reasons"]) != (expected == "hold")
    ):
        raise ValueError(f"{case}: {result}")


def main():
    runpy.run_path(str(TEMPLATE))["project"](HERE)
    subprocess.run(["cue", "vet", "-c", ".", "./modules"], check=True, cwd=HERE)
    routes = [
        ("cli", "locale-host", "direct"),
        ("desktop", "desktop-app-host", "direct"),
        ("sdk", "desktop-app-cloud", "direct"),
        ("cloud", "remote-cloud", "android"),
        ("cli", "remote-host", "android"),
    ]
    for client, worker, controller in routes:
        check(worker, fixture(client, worker, controller), "eligible")
    retry = fixture(attempt=2)
    check("reconciled retry", retry, "eligible")
    retry["claim"]["previous"] = "uncertain"
    check("unresolved prior attempt", retry, "hold")
    cases = [
        ("absent profile", lambda c: c.pop("activeProfile"), "invalid"),
        (
            "wrong profile",
            lambda c: c["activeProfile"].update(worker="remote-cloud"),
            "hold",
        ),
        (
            "stale profile",
            lambda c: c["activeProfile"].update(digest="sha256:" + "7" * 64),
            "hold",
        ),
        ("unbound input", lambda c: c["plan"].pop("prerequisiteDigest"), "invalid"),
        (
            "ambiguous order",
            lambda c: c["observations"][0]["span"].update(endNs=20),
            "hold",
        ),
        ("order", lambda c: c["observations"][4]["span"].update(endNs=33), "hold"),
        ("claim", lambda c: c["claim"].update(runId="0" * 64), "hold"),
        (
            "client",
            lambda c: c["observations"][0]["route"].update(client="sdk"),
            "hold",
        ),
        ("duplicate", lambda c: c["observations"].append(c["observations"][0]), "hold"),
        ("missing", lambda c: c["observations"].pop(), "hold"),
        ("uncertain", lambda c: c["claim"].update(state="uncertain"), "hold"),
        ("readback", lambda c: c["readback"].update(tree="e" * 40), "hold"),
        (
            "actor",
            lambda c: c["observations"][5].update(actorDigest="sha256:" + "2" * 64),
            "hold",
        ),
        ("stale", lambda c: c.update(nowNs=301_000_000_000), "hold"),
        (
            "android",
            lambda c: c["plan"]["route"].update(controller="android"),
            "invalid",
        ),
        ("sdk", lambda c: c["sdk"].update(fallback=True), "invalid"),
        (
            "recovery",
            lambda c: c["plan"]["recovery"].update(commit="e" * 40),
            "invalid",
        ),
        ("local claim", lambda c: c["claim"].update(store="local"), "invalid"),
        ("plugin version", lambda c: c["plugin"].update(version="unknown"), "invalid"),
        (
            "adapter",
            lambda c: c["plan"].update(adapterDigest="sha256:" + "0" * 64),
            "invalid",
        ),
        (
            "previous",
            lambda c: c["plan"].update(previousResult="unverified"),
            "invalid",
        ),
    ]
    for case, change, expected in cases:
        cycle = fixture()
        change(cycle)
        check(case, cycle, expected)
    for field in ("profileDigest", "prerequisiteDigest"):
        cycle = fixture()
        cycle["plan"][field] = cycle["readback"][field] = "sha256:" + "8" * 64
        cycle["activeProfile"]["digest"] = cycle["plan"]["profileDigest"]
        check(f"old evidence after changing {field}", cycle, "hold")
    print(
        f"PASS projection, CUE vet and {len(cases) + len(routes) + 4} synthetic cycles"
    )


if __name__ == "__main__":
    main()
