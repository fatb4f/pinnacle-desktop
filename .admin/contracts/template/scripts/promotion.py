"""Offline OTLP/JSON evidence adapter. Only the demo executes the bundled example."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

from project import ROOT, REPO, cue, project, require

EXAMPLE = ROOT / "examples/limit"
ARTIFACT = EXAMPLE / "step.py"
SPAN = "host.promotion.check"
FIELDS = ("packageName", "symbol", "contractDigest", "artifactDigest", "runId")


def unique(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, "duplicate key or attribute")
        obj[key] = value
    return obj


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def measure(artifact):
    # Conservative closure for this repository-local template, including the gate.
    paths = [REPO / "cue.mod/module.cue", *ROOT.rglob("*.cue")]
    manifest = {p.relative_to(REPO).as_posix(): digest(p.read_bytes()) for p in paths}
    encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    return dict(contractDigest=digest(encoded), artifactDigest=digest(artifact.read_bytes()))


def nanos(value):
    require(isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,19}", value),
            "expected decimal Unix nanoseconds")
    return int(value)


def normalize(batch):
    """Consume a dedicated batch. Reject other spans instead of dropping failures."""
    rows = []
    for resource in batch["resourceSpans"]:
        for scope in resource["scopeSpans"]:
            for span in scope["spans"]:
                require(span["name"] == SPAN and span.get("droppedAttributesCount", 0) == 0,
                        "unexpected span or dropped attributes")
                attrs = unique((a["key"], a["value"]) for a in span["attributes"])
                require(set(attrs) == {"host." + k for k in (*FIELDS, "check", "passed")},
                        "unexpected or missing evidence attributes")
                values = {}
                for key in (*FIELDS, "check", "passed"):
                    kind = "boolValue" if key == "passed" else "stringValue"
                    attr = attrs["host." + key]
                    require(set(attr) == {kind}, "ambiguous OTLP value")
                    values[key] = attr[kind]
                rows.append(dict(binding={k: values[k] for k in FIELDS},
                                 check=values["check"], passed=values["passed"],
                                 status=span.get("status", {}).get("code", 0),
                                 traceId=span["traceId"].lower(), spanId=span["spanId"].lower(),
                                 startNs=nanos(span["startTimeUnixNano"]),
                                 endNs=nanos(span["endTimeUnixNano"])))
    return rows


def decide(spec, review):
    # Place JSON under one data field, separate from the public package.
    data = json.dumps(dict(spec=spec, review=review), allow_nan=False)
    return json.loads(cue("export", ".", "-l", '"input"', "json:", "-",
                          "-e", "#Gate(input.spec, input.review)", source=data))


def evaluate(package, artifact, target, raw):
    package = package.resolve()
    require(package.is_relative_to(ROOT), "package outside the template")
    project(ROOT)
    if package != ROOT:
        project(package)
    spec = json.loads(cue("export", ".", "-e", "#Architecture", cwd=package))
    rows = normalize(json.loads(raw, object_pairs_hook=unique))
    review = dict(target=target, measured=measure(artifact), spans=rows, nowNs=time.time_ns())
    verdict = decide(spec, review)
    return dict(verdict=verdict, review=review, otlpDigest=digest(raw))


def demo():
    # Load exactly the bytes being measured. Never execute a supplied artifact.
    source = ARTIFACT.read_bytes()
    target = dict(packageName="limit", symbol="#Step", runId=secrets.token_hex(16),
                  **measure(ARTIFACT))
    require(target["artifactDigest"] == digest(source), "candidate changed")
    impl = {}
    exec(compile(source, str(ARTIFACT), "exec"), impl)
    spans = []
    for name, level, correction in [("nominal", 37, 8), ("lower", 1, -8), ("upper", 97, 8)]:
        expected = json.loads(cue("export", ".", "-e", f"#Step({level},{correction})", cwd=EXAMPLE))
        start = time.time_ns()
        actual = impl["step"](level, correction)
        passed = type(actual) is int and actual == expected
        end = time.time_ns()
        attrs = [{"key": "host." + k, "value": {"stringValue": v}}
                 for k, v in dict(target, check=name).items()]
        attrs.append({"key": "host.passed", "value": {"boolValue": passed}})
        spans.append(dict(name=SPAN, traceId=secrets.token_hex(16), spanId=secrets.token_hex(8),
                          startTimeUnixNano=str(start), endTimeUnixNano=str(end),
                          attributes=attrs, status={"code": 1 if passed else 2}))
    return target, {"resourceSpans": [{"scopeSpans": [{"spans": spans}]}]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    sample = commands.add_parser("demo")
    sample.add_argument("--save", type=Path, help="new directory for target and OTLP files")
    verify = commands.add_parser("verify")
    verify.add_argument("target", type=Path)
    verify.add_argument("otlp", type=Path)
    verify.add_argument("--package", type=Path, default=EXAMPLE)
    verify.add_argument("--artifact", type=Path, default=ARTIFACT)
    args = parser.parse_args()
    if args.command == "demo":
        target, batch = demo()
        raw = json.dumps(batch).encode()
        if args.save:
            args.save.mkdir(mode=0o700)
            (args.save / "target.json").write_text(json.dumps(target))
            (args.save / "otlp.json").write_bytes(raw)
        receipt = evaluate(EXAMPLE, ARTIFACT, target, raw)
    else:
        target = json.loads(args.target.read_bytes(), object_pairs_hook=unique)
        receipt = evaluate(args.package, args.artifact, target, args.otlp.read_bytes())
    print(json.dumps(receipt, indent=2))
    return 0 if receipt["verdict"]["decision"] == "eligible" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.CalledProcessError) as err:
        print(f"Invalid promotion input or evaluation failure: {err}", file=sys.stderr)
        sys.exit(2)
