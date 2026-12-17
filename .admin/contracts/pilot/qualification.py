"""Run the pilot observer in a clean checkout. Offline evidence can only be provisional."""

import argparse
import json
import runpy
import secrets
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]
TEMPLATE = ROOT.parent / "template"


def load_template():
    # promotion.py uses its own sibling project.py. Keep pilot imports isolated.
    previous = sys.modules.pop("project", None)
    sys.path.insert(0, str(TEMPLATE / "scripts"))
    try:
        return runpy.run_path(str(TEMPLATE / "scripts/promotion.py"))
    finally:
        sys.path.pop(0)
        sys.modules.pop("project", None)
        if previous is not None:
            sys.modules["project"] = previous


promotion = load_template()
cue, require = promotion["cue"], promotion["require"]
digest, normalize, unique = (
    promotion["digest"],
    promotion["normalize"],
    promotion["unique"],
)


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def git(*args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", *args], cwd=REPO, text=True
    ).strip()


def measure():
    """Bind the observer, test corpus, generated code and contract imports to Git HEAD."""
    revision = git("rev-parse", "--verify", "HEAD")
    require(
        not git("status", "--porcelain=v1", "--untracked-files=all"), "dirty candidate"
    )

    def manifest(paths):
        out = {}
        for path in paths:
            require(not path.is_symlink(), "symlink in measured source")
            out[path.relative_to(REPO).as_posix()] = digest(path.read_bytes())
        # Include ignored source files in discovery and refuse to qualify them.
        git("ls-files", "--error-unmatch", "--", *out)
        return out

    contracts = manifest(
        [REPO / "cue.mod/module.cue", *ROOT.rglob("*.cue"), *TEMPLATE.rglob("*.cue")]
    )
    artifacts = manifest(
        [
            *ROOT.rglob("*.py"),
            *ROOT.rglob("*.json"),
            TEMPLATE / "scripts/project.py",
            TEMPLATE / "scripts/promotion.py",
            REPO / "pyproject.toml",
            REPO / "uv.lock",
        ]
    )
    return revision, {
        "contractDigest": digest(encode(contracts)),
        "artifactDigest": digest(encode({"revision": revision, "files": artifacts})),
    }


def bind(revision, measurements):
    return dict(
        packageName="pilot",
        symbol="#EvaluateQualification",
        runId=revision + "-" + secrets.token_hex(16),
        **measurements,
    )


def observations(coverage):
    """Both suites raise on the first failed invariant. Require complete measurements too."""
    det, gen = coverage["deterministic"], coverage["generated"]

    def exact(**counts):
        return all(
            type(det.get(key)) is int and det[key] == n for key, n in counts.items()
        )

    general = exact(general=45, controls=3)
    groups = ("stale", "writer", "conflict", "reconciled", "interrupted")
    generated = (
        all(
            type(gen.get(k)) is int and gen[k] > 0
            for k in (*groups, "examples", "steps")
        )
        and sum(gen[k] for k in groups) == gen["steps"]
    )
    recovery = exact(writes=896, duplicateWrites=0, unintendedChanges=0)
    return {
        "discovery-completeness": general,
        "identity-integrity": general and exact(undetected=0),
        "graph-integrity": general and exact(combined=35),
        "conflict-zero-write": general and exact(combined=35, unsafeAttempts=0),
        "missing-link-recovery": recovery and exact(missing=127),
        "lost-response-recovery": recovery and exact(lost=127),
        "concurrent-drift": generated and exact(concurrency=3),
        "conversation-integrity": exact(
            conversation=12, conversationControl=1, provenance=3
        ),
        "independent-verification": exact(independent=2),
        "idempotent-replay": recovery and exact(finalReplays=254, replayWrites=0),
    }


def resource(revision, coverage):
    return {
        "attributes": [
            {"key": "host.candidateRevision", "value": {"stringValue": revision}},
            {
                "key": "host.coverageDigest",
                "value": {"stringValue": digest(encode(coverage))},
            },
        ]
    }


def batch(target, coverage, started, finished):
    """The spans cover a shared deterministic campaign and a subsequent stateful campaign."""
    spans = []
    trace = secrets.token_hex(16)
    for name, passed in observations(coverage).items():
        attrs = [
            {"key": "host." + k, "value": {"stringValue": v}}
            for k, v in dict(target["binding"], check=name).items()
        ]
        attrs.append({"key": "host.passed", "value": {"boolValue": passed}})
        spans.append(
            {
                "name": promotion["SPAN"],
                "traceId": trace,
                "spanId": secrets.token_hex(8),
                "startTimeUnixNano": str(started),
                "endTimeUnixNano": str(
                    finished
                    if name == "concurrent-drift"
                    else coverage["deterministicEndNs"]
                ),
                "attributes": attrs,
                "status": {"code": 1 if passed else 2},
            }
        )
    return {
        "resourceSpans": [
            {
                "resource": resource(target["candidateRevision"], coverage),
                "scopeSpans": [
                    {"scope": {"name": "host.pilot.offline"}, "spans": spans}
                ],
            }
        ]
    }


def decide(payload):
    return json.loads(
        cue(
            "export",
            ".",
            "-l",
            '"input"',
            "json:",
            "-",
            "-e",
            "#EvaluateQualification(input)",
            cwd=ROOT,
            source=encode(payload).decode(),
        )
    )


def evaluate(target, coverage, raw):
    revision, measured = measure()
    report = json.loads(raw, object_pairs_hook=unique)
    rows = normalize(report)
    (group,) = report["resourceSpans"]
    observed = group["resource"]["attributes"][0]["value"]["stringValue"]
    require(
        group["resource"] == resource(observed, coverage),
        "invalid resource or coverage digest",
    )
    results = observations(coverage)
    for row in rows:
        require(
            row["passed"] is False or results.get(row["check"]) is True,
            "positive span without matching measurement",
        )
    review = {
        "target": target["binding"],
        "measured": measured,
        "spans": rows,
        "nowNs": time.time_ns(),
    }
    inputs = {
        "review": review,
        "candidateRevision": target["candidateRevision"],
        "measuredRevision": revision,
        "observedRevisions": [observed for row in rows],
    }
    verdict = decide(inputs)
    return {"inputs": inputs, "verdict": verdict, "otlpDigest": digest(raw)}


def observe():
    require(__debug__, "optimize mode disables assertions")
    revision, measured = measure()
    target = {"candidateRevision": revision, "binding": bind(revision, measured)}
    runpy.run_path(str(ROOT / "project.py"))["project"]()
    from regressions import deterministic
    from stateful import generated

    started = time.time_ns()
    # Exercise the real wire decoders against a mocked transport as well as
    # the controller's normalized-data scenarios. A failure emits no success.
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "unittest",
            "test_schema",
            "test_controller",
            "test_github_io",
            "test_qualification",
        ],
        cwd=ROOT,
        check=True,
    )
    coverage = {"deterministic": deterministic(), "deterministicEndNs": time.time_ns()}
    coverage["generated"] = generated()
    raw = encode(batch(target, coverage, started, time.time_ns()))
    return target, coverage, raw


def destination(path):
    resolved = path.resolve()
    require(
        not any((p / ".git").exists() for p in resolved.parents),
        "save outside any checkout",
    )
    require(not resolved.exists(), "choose a new evidence directory")
    return resolved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--save", type=Path, help="create a new private evidence directory outside Git"
    )
    source.add_argument(
        "--verify",
        type=Path,
        help="recheck a trusted local bundle against HEAD and current time",
    )
    args = parser.parse_args()
    if args.save:
        directory = destination(args.save)
        target, coverage, raw = observe()
    else:
        target = json.loads(
            (args.verify / "target.json").read_bytes(), object_pairs_hook=unique
        )
        coverage = json.loads(
            (args.verify / "coverage.json").read_bytes(), object_pairs_hook=unique
        )
        raw = (args.verify / "otlp.json").read_bytes()
    receipt = evaluate(target, coverage, raw)
    if args.save:
        directory.mkdir(mode=0o700)
        for name, data in [
            ("target", encode(target)),
            ("coverage", encode(coverage)),
            ("otlp", raw),
            ("receipt", encode(receipt)),
        ]:
            (directory / (name + ".json")).write_bytes(data)
    print(
        json.dumps(
            {
                "target": target,
                "coverage": coverage,
                "verdict": receipt["verdict"],
                "otlpDigest": receipt["otlpDigest"],
            },
            indent=2,
        )
    )
    return 0 if receipt["verdict"]["decision"] == "provisional" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
        OSError,
        subprocess.CalledProcessError,
    ) as err:
        print(
            f"Invalid qualification input or evaluation failure: {err}", file=sys.stderr
        )
        sys.exit(2)
