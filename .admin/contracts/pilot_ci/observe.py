"""Read fresh platform metadata and measured source; never execute the candidate.

This reviewed workflow adapter has no commissioned observer trust anchor or
durable replay service. It reports consistency and an explicit hosted HOLD.
The independent verifier's authenticated port remains a separate review step.
"""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from github_read import read_run, read_snapshot
from runner import digest_bytes, digest_json, git, measure_checkout, private_write, select_profile
from verify import DEFAULT_TRUST, evidence_check, normalize_otlp, strict_json, verify_otlp


def observe(args):
    # Artifact JSON cannot choose a target, clock, observer or profile.
    profile = select_profile(args.pr, "fatb4f/pinnacle-desktop", args.base)
    head = measure_checkout(args.candidate.resolve(), args.head, args.base)
    harness_root = HERE.parents[2]
    revision = git(harness_root, "rev-parse", "HEAD")
    harness = measure_checkout(harness_root, revision)
    if revision != os.environ.get("GITHUB_SHA"):
        raise ValueError("observer workflow revision differs from event")
    run_id = os.environ["GITHUB_RUN_ID"]
    attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    snapshot = read_snapshot(profile["repository"], args.pr, expected_base=args.base, expected_head=args.head)
    platform = read_run(profile["repository"], int(run_id), attempt)
    raw = (args.evidence / "observations.otlp.json").read_bytes()
    target = strict_json((args.evidence / "target.json").read_bytes())
    toolchain = strict_json((args.evidence / "toolchain.json").read_bytes())
    policy = strict_json((HERE / "tools.json").read_bytes())
    measured = {"artifactDigest": head["artifactDigest"], "contractDigest": head["contractDigest"],
                "harnessDigest": harness["artifactDigest"], "toolchainDigest": digest_json(toolchain)}
    expected = {"repository": profile["repository"], "pr": args.pr, "baseRef": profile["baseRef"],
                "base": args.base, "headRef": profile["headRef"], "head": args.head,
                "tree": head["tree"], "workflowRevision": revision, "runId": run_id,
                "attempt": attempt, "mode": "hosted", "profile": profile["name"], **measured}
    gaps = []
    if target != expected:
        gaps.append("uploaded-target-mismatch")
    # The serialized tool measurement is still evidence, not self-authentication.
    tools = toolchain.get("tools", {})
    if (tools.get("python", {}).get("version") != policy["python"]["version"]
            or tools.get("cue", {}).get("sha256") != policy["cue"]["binarySha256"]
            or tools.get("packages", {}).get("pydantic", {}).get("version") != policy["pydantic"]["version"]
            or toolchain.get("toolPolicyDigest") != digest_json(policy)
            or toolchain.get("lockDigest") != digest_bytes((HERE / "requirements-schema.txt").read_bytes())
            or re.fullmatch(r"sha256:[0-9a-f]{64}", str(toolchain.get("image"))) is None):
        gaps.append("toolchain-policy-mismatch")
    if platform.get("workflowRevision") != revision or not platform.get("complete"):
        gaps.append("workflow-provenance-unverified")
    if (platform.get("event") != "push" or platform.get("headBranch") != "ci/pilot-hosted-15"
            or platform.get("workflowPath") != ".github/workflows/pilot-hosted.yml"):
        gaps.append("unexpected-workflow-entrypoint")
    jobs = platform.get("jobs", [])
    execution = [j for j in jobs if j.get("name") == "Execute fixed schema profile"]
    if len(execution) != 1 or execution[0].get("conclusion") != "success":
        gaps.append("executor-job-not-successful")
    artifacts = [item for item in platform.get("artifacts", [])
                 if item.get("name") == f"pilot-15-{run_id}-{attempt}"]
    if (len(artifacts) != 1 or artifacts[0].get("expired") is not False
            or type(artifacts[0].get("id")) is not int or artifacts[0]["id"] <= 0
            or type(artifacts[0].get("size_in_bytes")) is not int or artifacts[0]["size_in_bytes"] <= 0
            or re.fullmatch(r"sha256:[0-9a-f]{64}", str(artifacts[0].get("digest"))) is None):
        gaps.append("artifact-provenance-mismatch")
    if not snapshot.get("complete") or not snapshot.get("fixtureIntact"):
        gaps.append("discovery-incomplete")
    observations = normalize_otlp(raw)
    results = strict_json((args.evidence / "results.json").read_bytes())
    required = {c["name"]: c for c in profile["checks"]}
    result_fields = {"check", "passed", "reason", "exitCode", "tests", "startNs", "endNs", "logDigest"}
    if (type(results) is not list or any(type(r) is not dict or set(r) != result_fields for r in results)
            or Counter(r.get("check") for r in results) != Counter(required.keys())
            or any(r.get("passed") is not True or type(r.get("exitCode")) is not int or r.get("exitCode") != 0
                   or type(r.get("tests")) is not int
                   or any(type(r.get(field)) is not int or r[field] <= 0 for field in ("startNs", "endNs"))
                   or type(r.get("reason")) is not str
                   or re.fullmatch(r"sha256:[0-9a-f]{64}", str(r.get("logDigest"))) is None
                   or r.get("tests") != len(required.get(r.get("check"), {}).get("tests", [])) for r in results)):
        gaps.append("required-result-missing-or-failed")
    else:
        by_check = {r["check"]: r for r in results}
        if any(item["check"] not in by_check or any(
                item[field] != by_check[item["check"]][field] for field in ("startNs", "endNs", "passed"))
               for item in observations):
            gaps.append("result-observation-mismatch")
    now = time.time_ns()
    trust = DEFAULT_TRUST | {
        "discoveryComplete": bool(snapshot.get("complete") and snapshot.get("fixtureIntact")),
        "identityCurrent": snapshot.get("head") == args.head and snapshot.get("base") == args.base and snapshot.get("tree") == head["tree"],
        "workflowVerified": not gaps and platform.get("workflowRevision") == revision,
        "cancelled": bool(platform.get("cancelled")), "observerFailed": bool(gaps),
    }
    # Approval, isolation attestation, observer authentication and replay ownership
    # remain unset. The platform read token is not an admission credential.
    review = {"target": expected, "observations": observations, "measured": measured, "nowNs": now, "trust": trust}
    consistency = evidence_check(review)
    verdict = verify_otlp(expected, raw, measured, now_ns=now, trust=trust)
    verdict["reasons"] = sorted(set(verdict["reasons"] + gaps))
    summary = {"hostedDecision": verdict, "consistency": consistency,
               "exactHeadApprovals": snapshot.get("approvals", []),
               "baseApproval": "unverified", "harnessApproval": "unverified",
               "observerAnchor": "not-commissioned", "platformRun": run_id, "attempt": attempt}
    private_write(args.output, summary)
    print(json.dumps({"hostedDecision": "hold", "pilotDecision": "hold", "consistent": consistency["consistent"], "reasons": verdict["reasons"]}))
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        return observe(args)
    except Exception as exc:
        # No raw candidate contents or HTTP authentication headers in Actions logs.
        failure = {"hostedDecision": {"decision": "hold", "pilotDecision": "hold", "reasons": ["observer-failure"], "required": []},
                   "consistency": {"consistent": False, "reasons": ["observer-failure"], "required": []},
                   "observerAnchor": "not-commissioned", "errorType": type(exc).__name__}
        try:
            private_write(args.output, failure)
        except (ValueError, OSError):
            pass  # An absent/failed decision artifact remains a required-check failure.
        print(json.dumps(failure))
        return 1


if __name__ == "__main__":
    sys.exit(main())
