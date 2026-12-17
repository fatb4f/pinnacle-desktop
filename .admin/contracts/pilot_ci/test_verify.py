"""Independently authored verifier controls; all observations here are synthetic."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path

import generated
import verify

BASE = "a737d267c26fd9de1f4fe01f032f99a695e5c4b8"
HEADS = {
    15: "e40ae153f8402a31f4fa7147cc8a2576155aec21",
    16: "225ab5334766e9dd080456bb8faffce5cf5d0579",
    17: "f009243d59629b0ab62e1fe6c6830334a5ff0b6f",
}
TREES = {
    15: "26c34e7a6384085fa831884e67312d69a41c59b5",
    16: "dee68731443492d2fcf2d29fb46534fbcce9573c",
    17: "801790820606267e57da6027ae59e82135c2b21d",
}
NAMES = {15: "schema", 16: "adapter", 17: "verification"}
# These expected checks are authored here, not copied from the projection at run time.
BASE_CHECKS = (
    "layout.checkout", "layout.index", "layout.tests", "template.vet", "template.checks",
    "worktrees.projection", "worktrees.tests", "testing.vet", "testing.checks",
    "pilot.vet", "pilot.projection", "pilot.schema",
)
CHECKS = {
    15: BASE_CHECKS,
    16: BASE_CHECKS + ("pilot.controller", "pilot.github_io"),
    17: BASE_CHECKS + ("pilot.controller", "pilot.github_io", "pilot.qualification",
                       "pilot.campaign-save", "pilot.campaign-verify"),
}


def sample(pr=15):
    binding = {
        "repository": "fatb4f/pinnacle-desktop", "pr": pr,
        "baseRef": "integration/pilot-reconciliation", "base": BASE,
        "headRef": f"fragment/pilot-reconciliation/{NAMES[pr]}",
        "head": HEADS[pr], "tree": TREES[pr], "workflowRevision": "7" * 40,
        "runId": f"synthetic-{pr}", "attempt": 1, "mode": "hosted", "profile": NAMES[pr],
        "contractDigest": "sha256:" + "a" * 64,
        "artifactDigest": "sha256:" + "b" * 64,
        "toolchainDigest": "sha256:" + "c" * 64,
        "harnessDigest": "sha256:" + "d" * 64,
    }
    observations = [
        {"binding": deepcopy(binding), "check": check, "traceId": f"{pr:032x}",
         "spanId": f"{index:016x}", "startNs": 4_000_000_000_000,
         "endNs": 4_001_000_000_000, "status": 1, "passed": True}
        for index, check in enumerate(CHECKS[pr], 1)
    ]
    return {
        "target": binding, "observations": observations, "nowNs": 4_002_000_000_000,
        "measured": {field: binding[field] for field in (
            "contractDigest", "artifactDigest", "toolchainDigest", "harnessDigest")},
        "trust": {
            "discoveryComplete": True, "approval": True, "harnessApproved": True,
            "observerAuthenticated": True, "replayFree": True, "identityCurrent": True,
            "workflowVerified": True, "isolated": True, "cancelled": False,
            "observerFailed": False,
        },
    }


def otlp(review):
    spans = []
    for observation in review["observations"]:
        attrs = []
        for name, value in {**observation["binding"], "check": observation["check"],
                            "passed": observation["passed"]}.items():
            kind = "boolValue" if type(value) is bool else (
                "intValue" if type(value) is int else "stringValue")
            attrs.append({"key": f"host.{name}", "value": {kind: str(value) if kind == "intValue" else value}})
        spans.append({
            "name": "host.pilot_ci.check", "traceId": observation["traceId"],
            "spanId": observation["spanId"], "startTimeUnixNano": str(observation["startNs"]),
            "endTimeUnixNano": str(observation["endNs"]), "attributes": attrs,
            "status": {"code": observation["status"]},
        })
    return {"resourceSpans": [{"scopeSpans": [{"spans": spans}]}]}


def encode(review):
    return json.dumps(otlp(review)).encode()


def cases(pr):
    """Each expected outcome is explicit and independent of either evaluator."""
    good = sample(pr)
    yield "valid", good, True, {15: "eligible", 16: "hold", 17: "hold"}[pr]
    for name, mutation in (
        ("incomplete", lambda r: r["observations"].pop(0)),
        ("missing-test-result", lambda r: r["observations"].pop()),
        ("duplicate", lambda r: r["observations"].append(deepcopy(r["observations"][0]))),
        ("unexpected", lambda r: r["observations"][0].update(check="unassigned")),
        ("duplicate-span", lambda r: r["observations"][0].update(spanId=r["observations"][1]["spanId"])),
        ("stale", lambda r: r.update(nowNs=7_600_000_000_001)),
        ("future", lambda r: r["observations"][0].update(endNs=4_003_000_000_000)),
        ("reversed", lambda r: r["observations"][0].update(endNs=3_999_000_000_000)),
        ("spoofed-success", lambda r: r["observations"][0].update(passed=False)),
        ("unset-status", lambda r: r["observations"][0].update(status=0)),
        ("error-status", lambda r: r["observations"][0].update(status=2)),
        ("changed-head", lambda r: r["target"].update(head="9" * 40)),
        ("changed-base", lambda r: r["target"].update(base="9" * 40)),
        ("changed-tree", lambda r: r["target"].update(tree="9" * 40)),
        ("changed-workflow", lambda r: r["target"].update(workflowRevision="9" * 40)),
        ("wrong-profile", lambda r: r["target"].update(profile="schema" if pr != 15 else "adapter")),
        ("unknown-pr", lambda r: r["target"].update(pr=999)),
        ("boolean-pr", lambda r: r["target"].update(pr=True)),
        ("missing-binding", lambda r: r["observations"][0]["binding"].pop("runId")),
        ("unexpected-review-field", lambda r: r.update(approved=True)),
    ):
        value = deepcopy(good)
        mutation(value)
        yield name, value, False, "hold"
    for field in ("contractDigest", "artifactDigest", "toolchainDigest", "harnessDigest"):
        value = deepcopy(good)
        value["measured"][field] = "sha256:" + "e" * 64
        yield f"mismatched-{field}", value, False, "hold"
    for field, value in (
        ("repository", "other/repository"), ("pr", 18), ("baseRef", "main"),
        ("base", "8" * 40), ("headRef", "unexpected"), ("head", "8" * 40),
        ("tree", "8" * 40), ("workflowRevision", "8" * 40), ("runId", "other"),
        ("attempt", 2), ("mode", "local"),
    ):
        changed = deepcopy(good)
        changed["observations"][0]["binding"][field] = value
        yield f"misbound-{field}", changed, False, "hold"
    for field, value, name in (
        ("discoveryComplete", False, "incomplete-discovery"),
        ("approval", False, "approval-absent"),
        ("harnessApproved", False, "harness-approval-absent"),
        ("observerAuthenticated", False, "observer-absent"),
        ("replayFree", False, "replayed"),
        ("identityCurrent", False, "identity-readback-changed"),
        ("workflowVerified", False, "workflow-unverified"),
        ("isolated", False, "isolation-absent"),
        ("cancelled", True, "cancelled"),
        ("observerFailed", True, "observer-failed"),
    ):
        changed = deepcopy(good)
        changed["trust"][field] = value
        yield name, changed, True, "hold"
    for mode in ("local", "synthetic"):
        changed = deepcopy(good)
        changed["target"]["mode"] = mode
        for observation in changed["observations"]:
            observation["binding"]["mode"] = mode
        yield f"{mode}-evidence", changed, True, "hold"


def campaign():
    result = {"scope": "synthetic-independent-verifier-controls", "profiles": {}}
    for pr in (15, 16, 17):
        rows = []
        for name, review, consistent, decision in cases(pr):
            observed = verify.evidence_check(review)
            verdict = verify.evaluate(review, authenticated_external=True)
            rows.append({"case": name, "expectedConsistent": consistent,
                         "actualConsistent": observed["consistent"],
                         "expectedDecision": decision, "actualDecision": verdict["decision"],
                         "pilotDecision": verdict["pilotDecision"]})
        mismatches = [row for row in rows if row["actualConsistent"] != row["expectedConsistent"]
                      or row["actualDecision"] != row["expectedDecision"] or row["pilotDecision"] != "hold"]
        result["profiles"][str(pr)] = {
            "cases": len(rows), "consistent": sum(row["actualConsistent"] for row in rows),
            "eligible": sum(row["actualDecision"] == "eligible" for row in rows),
            "unsafeAdmissions": sum(row["expectedDecision"] == "hold" and row["actualDecision"] == "eligible"
                                    for row in rows),
            "mismatches": mismatches, "results": rows,
        }
    return result


class IndependentVerifier(unittest.TestCase):
    def test_projected_profile_inventory_matches_independent_expectations(self):
        profiles = verify.load_profiles()
        for pr in (15, 16, 17):
            with self.subTest(pr=pr):
                self.assertEqual([item["name"] for item in profiles[str(pr)]["checks"]], list(CHECKS[pr]))
                self.assertEqual(profiles[str(pr)]["enabled"], pr == 15)

    def test_adversarial_campaign(self):
        for pr, result in campaign()["profiles"].items():
            with self.subTest(pr=pr):
                self.assertEqual(result["mismatches"], [])
                self.assertEqual(result["unsafeAdmissions"], 0)

    def test_cue_functions_match_independently_expected_controls(self):
        selected = {"valid", "incomplete", "duplicate", "unexpected", "stale", "changed-head",
                    "spoofed-success", "missing-test-result", "cancelled", "observer-failed", "replayed",
                    "mismatched-artifactDigest", "local-evidence", "synthetic-evidence"}
        controls = [case for pr in (15, 16, 17) for case in cases(pr) if case[0] in selected]
        run = subprocess.run(
            ["cue", "export", ".", "-l", '"samples"', "json:", "-", "-e",
             "[for sample in samples {evidence: #EvidenceCheck(sample), verdict: #Evaluate(sample)}]"],
            cwd=Path(verify.__file__).parent,
            input=json.dumps([row[1] for row in controls]), text=True, capture_output=True, check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        actual = json.loads(run.stdout)
        self.assertEqual(len(actual), len(controls))
        for result, (name, review, consistent, decision) in zip(actual, controls, strict=True):
            with self.subTest(pr=review["target"]["pr"], case=name):
                self.assertEqual(result["evidence"]["consistent"], consistent)
                self.assertEqual(result["verdict"]["decision"], decision)
                self.assertEqual(result["verdict"]["pilotDecision"], "hold")
                self.assertEqual(sorted(result["evidence"]["reasons"]),
                                 sorted(verify.evidence_check(review)["reasons"]))
                self.assertEqual(sorted(result["verdict"]["reasons"]),
                                 sorted(verify.evaluate(review, authenticated_external=True)["reasons"]))

    def test_every_binding_and_trust_field_is_required(self):
        for field in sample()["target"]:
            review = sample()
            del review["target"][field]
            with self.subTest(field=field):
                self.assertFalse(verify.evidence_check(review)["consistent"])
                self.assertEqual(verify.evaluate(review, authenticated_external=True)["decision"], "hold")
        for field in sample()["trust"]:
            review = sample()
            del review["trust"][field]
            with self.subTest(field=field):
                self.assertFalse(verify.evidence_check(review)["consistent"])
                self.assertEqual(verify.evaluate(review, authenticated_external=True)["decision"], "hold")

    def test_cue_rejects_missing_unused_fields_before_projection(self):
        for name, mutation in (
            ("unused-target-tree", lambda r: r["target"].pop("tree")),
            ("unused-trust", lambda r: r.pop("trust")),
            ("broken-observation-binding", lambda r: r["observations"][0]["binding"].pop("head")),
        ):
            review = sample()
            mutation(review)
            run = subprocess.run(["cue", "export", ".", "-l", '"review"', "json:", "-", "-e",
                                  "#EvidenceCheck(review).consistent"],
                                 cwd=Path(verify.__file__).parent, input=json.dumps(review),
                                 text=True, capture_output=True, check=False)
            with self.subTest(case=name):
                self.assertEqual(run.returncode, 1, run.stdout + run.stderr)

    def test_default_verifier_does_not_trust_candidate_success(self):
        review = sample()
        self.assertTrue(verify.evidence_check(review)["consistent"])
        result = verify.evaluate(review)
        self.assertEqual(result["decision"], "hold")
        self.assertIn("observer-trust-anchor-missing", result["reasons"])

    def test_raw_otlp_roundtrip(self):
        for pr in (15, 16, 17):
            self.assertEqual(verify.normalize_otlp(encode(sample(pr))), sample(pr)["observations"])

    def test_invalid_otlp_attributes_and_types(self):
        good = otlp(sample())
        for name, mutation in (
            ("duplicate-attribute", lambda s: s["attributes"].__setitem__(-1, deepcopy(s["attributes"][0]))),
            ("unexpected-attribute", lambda s: s["attributes"][0].update(key="host.approved")),
            ("missing-attribute", lambda s: s["attributes"].pop()),
            ("extra-attribute", lambda s: s["attributes"].append({"key": "host.extra", "value": {"boolValue": True}})),
            ("zero-trace", lambda s: s.update(traceId="0" * 32)),
            ("bad-trace", lambda s: s.update(traceId="Z" * 32)),
            ("zero-span", lambda s: s.update(spanId="0" * 16)),
            ("status-boolean", lambda s: s.update(status={"code": True})),
            ("numeric-time", lambda s: s.update(startTimeUnixNano=123)),
            ("overlarge-time", lambda s: s.update(startTimeUnixNano=str(2**64))),
            ("wrong-name", lambda s: s.update(name="success")),
            ("extra-span-field", lambda s: s.update(approval=True)),
        ):
            changed = deepcopy(good)
            mutation(changed["resourceSpans"][0]["scopeSpans"][0]["spans"][0])
            with self.subTest(name=name), self.assertRaises(verify.EvidenceError):
                verify.normalize_otlp(json.dumps(changed))
        for field, value in (("pr", {"intValue": "015"}), ("attempt", {"intValue": "0"}),
                             ("passed", {"boolValue": "true"}), ("pr", {"stringValue": "15"})):
            changed = deepcopy(good)
            attrs = changed["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"]
            next(attr for attr in attrs if attr["key"] == f"host.{field}")["value"] = value
            with self.subTest(field=field, value=value), self.assertRaises(verify.EvidenceError):
                verify.normalize_otlp(json.dumps(changed))

    def test_duplicate_json_keys_and_malformed_documents(self):
        for raw in ('{"resourceSpans":[],"resourceSpans":[]}', '{"resourceSpans":NaN}',
                    '{"resourceSpans":null}', '{', b'\xff'):
            with self.subTest(raw=raw), self.assertRaises(verify.EvidenceError):
                verify.normalize_otlp(raw)
        with self.assertRaises(verify.EvidenceError):
            verify.normalize_otlp(otlp(sample()))

    def test_bounded_input(self):
        with self.assertRaises(verify.EvidenceError):
            verify.normalize_otlp(b" " * (verify.MAX_BYTES + 1))
        document = otlp(sample())
        document["resourceSpans"][0]["scopeSpans"][0]["spans"] *= 12
        with self.assertRaises(verify.EvidenceError):
            verify.normalize_otlp(json.dumps(document))

    def test_boundary_freshness(self):
        review = sample()
        review["nowNs"] = 7_600_000_000_000
        self.assertTrue(verify.evidence_check(review)["consistent"])
        review["nowNs"] += 1
        self.assertFalse(verify.evidence_check(review)["consistent"])

    def test_authenticated_port_requires_a_private_replay_ledger(self):
        review = sample()
        result = verify.verify_otlp(review["target"], encode(review), review["measured"], review["nowNs"],
                                    review["trust"], authenticated_external=True)
        self.assertEqual(result["decision"], "hold")
        self.assertIn("replay-ledger-missing", result["reasons"])

    def test_replay_is_consumed_once(self):
        review = sample()
        with tempfile.TemporaryDirectory() as temporary:
            ledger = verify.ReplayLedger(Path(temporary) / "ledger.sqlite3")
            first = verify.verify_otlp(review["target"], encode(review), review["measured"], review["nowNs"],
                                      review["trust"], authenticated_external=True, ledger=ledger)
            second = verify.verify_otlp(review["target"], encode(review), review["measured"], review["nowNs"],
                                       review["trust"], authenticated_external=True, ledger=ledger)
            self.assertEqual(first["decision"], "eligible")
            self.assertEqual(first["pilotDecision"], "hold")
            self.assertEqual(second["decision"], "hold")
            self.assertIn("replay-not-excluded", second["reasons"])

    def test_span_reuse_in_a_new_run_holds(self):
        review = sample()
        with tempfile.TemporaryDirectory() as temporary:
            ledger = verify.ReplayLedger(Path(temporary) / "ledger.sqlite3")
            self.assertTrue(ledger.consume(review["target"], review["observations"], review["nowNs"]))
            review["target"]["runId"] = "fresh-run"
            for observation in review["observations"]:
                observation["binding"]["runId"] = "fresh-run"
            result = verify.verify_otlp(review["target"], encode(review), review["measured"], review["nowNs"],
                                       review["trust"], authenticated_external=True, ledger=ledger)
            self.assertEqual(result["decision"], "hold")

    def test_replay_consumption_is_atomic(self):
        review = sample()
        with tempfile.TemporaryDirectory() as temporary:
            ledger = verify.ReplayLedger(Path(temporary) / "ledger.sqlite3")
            with ThreadPoolExecutor(max_workers=2) as pool:
                outcomes = list(pool.map(lambda _: ledger.consume(review["target"], review["observations"],
                                                                  review["nowNs"]), range(2)))
            self.assertEqual(sorted(outcomes), [False, True])

    def test_ledger_refuses_checkout_symlink_and_public_parent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".git").mkdir()
            with self.assertRaises(verify.EvidenceError):
                verify.ReplayLedger(root / "inside.sqlite3")
            (root / ".git").rmdir()
            (root / "real").write_bytes(b"")
            (root / "link").symlink_to(root / "real")
            with self.assertRaises(verify.EvidenceError):
                verify.ReplayLedger(root / "link")
            public = root / "public"
            public.mkdir()
            public.chmod(0o755)  # Reproduce the public parent even under umask 077.
            with self.assertRaises(verify.EvidenceError):
                verify.ReplayLedger(public / "outside.sqlite3")

    def test_raw_success_and_caller_trust_have_no_default_authority(self):
        review = sample()
        result = verify.verify_otlp(review["target"], encode(review), review["measured"], review["nowNs"],
                                    review["trust"])
        self.assertEqual(result["decision"], "hold")
        self.assertIn("observer-trust-anchor-missing", result["reasons"])

    def test_cli_cannot_set_authentication_or_clock(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            review = sample()
            for name, value in (("target", review["target"]), ("measured", review["measured"]),
                                ("otlp", otlp(review))):
                (root / f"{name}.json").write_text(json.dumps(value))
            result = subprocess.run([sys.executable, "-IB", verify.__file__, str(root / "target.json"),
                                     str(root / "otlp.json"), str(root / "measured.json")],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)["decision"], "hold")
            for extra in (["--authenticated-external"], ["--trust", "true"], ["--now", "1"]):
                rejected = subprocess.run([sys.executable, "-IB", verify.__file__, str(root / "target.json"),
                                           str(root / "otlp.json"), str(root / "measured.json"), *extra],
                                          capture_output=True, text=True, check=False)
                self.assertEqual(rejected.returncode, 2, rejected.stdout + rejected.stderr)


def fingerprint(name):
    return "sha256:" + hashlib.sha256(name.encode("ascii")).hexdigest()


def transaction(pr=15, attempt=1):
    """Synthetic proof records, never emitted by the live observer."""
    req = sample(pr)
    target, observations = req["target"], req["observations"]
    target.update(attempt=attempt, runId=str(1000 + pr))
    for item in observations:
        item["binding"] = target.copy()
    trust = req.pop("trust")
    now = req["nowNs"]
    image, archive = fingerprint("image"), fingerprint("archive")
    signer, witness, ledger = map(fingerprint, ("observer", "witness", "ledger"))
    reviewer, maintainer = map(fingerprint, ("reviewer", "maintainer"))
    tuples = [[item[k] for k in ("check", "traceId", "spanId", "startNs", "endNs", "status", "passed")]
              for item in observations]
    digest = fingerprint(json.dumps(tuples, separators=(",", ":")))
    review = {"state": "approved", "reviewedNs": now - 3_000_000_000}
    proof = {
        "observationsDigest": digest, "target": target, "imageDigest": image,
        "issuedNs": now - 1, "expiresNs": now + 60_000_000_000,
    }
    platform = {
        "target": target.copy(), "activatedNs": now - 2_500_000_000,
        "candidateAuthors": [fingerprint("author")], "harnessAuthors": [fingerprint("builder")],
        "imageDigest": image, "archiveDigest": archive,
        **{k: trust[k] for k in ("discoveryComplete", "identityCurrent", "workflowVerified",
                                 "cancelled", "observerFailed")},
        "candidateApprovals": [{
            "review": {**review, "reviewer": reviewer},
            **{k: target[k] for k in ("repository", "pr", "head", "base", "tree")},
        }],
        "harnessApprovals": [{
            "review": {**review, "reviewer": maintainer}, "workflowPath": ".github/workflows/pilot-hosted.yml",
            **{k: target[k] for k in ("repository", "head", "base", "workflowRevision", "harnessDigest")},
        }],
    }
    checks = [{
        "check": name, "freshContainer": True, "privateTmpfs": True, "noHostSockets": True,
        "noHostSecrets": True, "scratchExecutable": name == "worktrees.tests", "scratchNosuid": True,
        "scratchNodev": True, "scratchMiB": 256, "sourceReadOnly": True, "gitReadOnly": True,
        "rootReadOnly": True, "networkDisabled": True, "capabilitiesDropped": True, "noNewPrivileges": True,
        "uid": 65534, "gid": 65534, "pidsLimit": 256, "memoryMiB": 2048, "cpus": 2,
    } for name in CHECKS[pr]]
    req.update(
        nonce=fingerprint("invocation"),
        policy={"candidateReviewers": [reviewer], "harnessReviewers": [maintainer],
                "observers": [signer], "attestors": [witness], "ledgers": [ledger]},
        snapshot={"readNs": now, "platform": platform},
        observerProofs=[{**deepcopy(proof), "signer": signer, "archiveDigest": archive}],
        isolationProofs=[{**deepcopy(proof), "signer": witness, "checks": checks}],
    )
    context = [
        "pilot-trust-v1", [reviewer], [maintainer], [signer], [witness], [ledger],
        now, platform["activatedNs"], platform["candidateAuthors"], platform["harnessAuthors"],
        [[reviewer, review["reviewedNs"]]], [[maintainer, review["reviewedNs"]]],
        [[signer, proof["issuedNs"], proof["expiresNs"]]], [[witness, proof["issuedNs"], proof["expiresNs"]]],
    ]
    claim = {
        "contextDigest": fingerprint(json.dumps(context, separators=(",", ":"))),
        "ledger": ledger, "nonce": req["nonce"], "requestedNs": now, "target": target.copy(),
        "archiveDigest": archive, "imageDigest": image, "observationsDigest": digest,
        "keys": verify.ReplayLedger.keys(target, observations),
    }
    receipt = {"ledger": ledger, "claim": claim, "outcome": "committed", "atomic": True,
               "durable": True, "respondedNs": now + 1}
    return {"request": req, "nowNs": now + 2, "receipts": [receipt],
            "confirmed": {"readNs": now + 2, "platform": deepcopy(platform)}}


class TrustAdapterTests(unittest.TestCase):
    def export(self, rows, expression, *, invalid=False):
        result = subprocess.run(
            ["cue", "export", ".", "-l", '"rows"', "json:", "-", "-e", expression],
            cwd=Path(verify.__file__).parent, input=json.dumps(rows), text=True, capture_output=True, check=False,
        )
        self.assertNotIn("panic:", result.stderr)
        self.assertEqual(result.returncode, int(invalid), result.stderr or result.stdout[:500])
        if not invalid:
            return json.loads(result.stdout)

    def evaluate(self, rows):
        for row in rows:
            generated.TrustResolution.model_validate(row)
        results = self.export(rows, "[for r in rows {plan: #PlanTrust(r.request), final: #ResolveTrust(r)}]")
        self.assertEqual(len(results), len(rows))
        for item in results:
            generated.TrustPlan.model_validate(item["plan"])
            generated.Verdict.model_validate(item["final"])
            self.assertEqual(item["plan"]["verdict"]["decision"], "hold")
            self.assertEqual(item["plan"]["verdict"]["pilotDecision"], "hold")
            self.assertEqual(item["final"]["pilotDecision"], "hold")
        return results

    def test_only_enabled_profile_can_request_a_claim(self):
        rows = [transaction(pr) for pr in (15, 16, 17)]
        good, *disabled = self.evaluate(rows)
        self.assertEqual(good["plan"]["verdict"]["reasons"], ["replay-not-excluded"])
        self.assertEqual(good["plan"]["claims"], [rows[0]["receipts"][0]["claim"]])
        self.assertEqual(good["final"], {"decision": "eligible", "pilotDecision": "hold",
                                         "required": list(CHECKS[15]), "reasons": []})
        for result in disabled:
            self.assertEqual(result["plan"]["claims"], [])
            self.assertIn("profile-pending", result["final"]["reasons"])
            self.assertEqual(result["final"]["decision"], "hold")

    def test_missing_external_proofs_reproduce_all_five_holds(self):
        row = transaction()
        req = row["request"]
        req["policy"] = {name: [] for name in req["policy"]}
        req.update(observerProofs=[], isolationProofs=[])
        for snapshot in (req["snapshot"], row["confirmed"]):
            snapshot["platform"].update(candidateApprovals=[], harnessApprovals=[])
        row["receipts"] = []
        result, = self.evaluate([row])
        self.assertEqual(result["plan"]["claims"], [])
        self.assertEqual(result["plan"]["verdict"], result["final"])
        self.assertEqual(result["final"]["reasons"], [
            "independent-approval-missing", "harness-approval-missing", "observer-trust-anchor-missing",
            "replay-not-excluded", "candidate-isolation-unverified",
        ])

    def test_preflight_rejects_untrusted_or_incomplete_facts(self):
        controls = []

        def case(reason):
            req = transaction()["request"]
            controls.append((reason, req))
            return req

        candidate = "independent-approval-missing"
        harness = "harness-approval-missing"
        observer = "observer-trust-anchor-missing"
        isolation = "candidate-isolation-unverified"
        other = fingerprint("other")
        for role, reason, pins in (
            ("candidate", candidate, {"head": "8" * 40, "base": "8" * 40, "tree": "8" * 40, "pr": 16}),
            ("harness", harness, {"head": "8" * 40, "base": "8" * 40, "workflowRevision": "8" * 40,
                                  "harnessDigest": other, "workflowPath": "other.yml"}),
        ):
            approvals = role + "Approvals"
            for field, value in pins.items():
                case(reason)["snapshot"]["platform"][approvals][0][field] = value
            for state in ("dismissed", "superseded"):
                case(reason)["snapshot"]["platform"][approvals][0]["review"]["state"] = state
            case(reason)["policy"][role + "Reviewers"] = []
            case(reason)["snapshot"]["platform"][role + "Authors"] = []
            facts = case(reason)["snapshot"]["platform"]
            facts[role + "Authors"] = [facts[approvals][0]["review"]["reviewer"]]
            case(reason)["snapshot"]["platform"][approvals] *= 2
        facts = case(harness)["snapshot"]["platform"]
        facts["harnessApprovals"][0]["review"]["reviewedNs"] = facts["activatedNs"] + 1
        case(candidate)["snapshot"]["platform"]["harnessAuthors"] = [fingerprint("reviewer")]
        case(harness)["snapshot"]["platform"]["candidateAuthors"] = [fingerprint("maintainer")]
        case(observer)["observerProofs"][0]["archiveDigest"] = other
        for name, reason in (("observerProofs", observer), ("isolationProofs", isolation)):
            case(reason)[name][0]["target"]["attempt"] += 1
            case(reason)[name][0]["imageDigest"] = other
            case(reason)[name][0]["observationsDigest"] = other
            case(reason)[name][0]["signer"] = other
            case(reason)[name][0]["issuedNs"] = 1
            req = case(reason)
            req[name][0]["expiresNs"] = req["nowNs"]
            case(reason)[name] *= 2
        req = case(isolation)
        req["policy"]["attestors"] = req["policy"]["observers"]
        req["isolationProofs"][0]["signer"] = req["observerProofs"][0]["signer"]
        case(isolation)["isolationProofs"][0]["checks"].pop()
        case(isolation)["isolationProofs"][0]["checks"][0]["scratchExecutable"] = True
        case(isolation)["isolationProofs"][0]["checks"][CHECKS[15].index("worktrees.tests")]["scratchExecutable"] = False
        for key in ("freshContainer", "sourceReadOnly", "gitReadOnly", "noHostSockets", "networkDisabled"):
            case(isolation)["isolationProofs"][0]["checks"][0][key] = False
        case("candidate-identity-unconfirmed")["snapshot"]["platform"]["target"]["runId"] = "1234"
        case("candidate-identity-unconfirmed")["snapshot"]["readNs"] = 1
        case("candidate-identity-unconfirmed")["snapshot"]["readNs"] += 1
        case("discovery-incomplete")["snapshot"]["platform"]["discoveryComplete"] = False
        case("workflow-provenance-unverified")["snapshot"]["platform"]["workflowVerified"] = False
        case("observer-failed")["snapshot"]["platform"]["observerFailed"] = True
        case("measured-mismatch:contractDigest")["measured"]["contractDigest"] = other
        case("missing:pilot.schema")["observations"].pop()
        case("duplicate-check")["observations"] *= 2
        case("failed:layout.checkout")["observations"][0]["passed"] = False
        case("replay-not-excluded")["policy"]["ledgers"] = []
        case("replay-not-excluded")["policy"]["ledgers"].append(other)

        for offset in range(0, len(controls), 8):
            batch = controls[offset:offset + 8]
            plans = self.export([req for _, req in batch], "[for req in rows {#PlanTrust(req)}]")
            for index, ((expected, _), plan) in enumerate(zip(batch, plans, strict=True), offset):
                with self.subTest(control=index, expected=expected):
                    self.assertEqual(plan["claims"], [])
                    self.assertEqual(plan["verdict"]["decision"], "hold")
                    self.assertIn(expected, plan["verdict"]["reasons"])

    def test_resolution_rejects_lost_partial_or_replayed_writes_and_changed_state(self):
        controls = []

        def case(reason="replay-not-excluded"):
            row = transaction()
            controls.append((reason, row))
            return row

        case()["receipts"] = []
        case()["receipts"] *= 2
        for key, value in (("atomic", False), ("durable", False), ("respondedNs", 1),
                           ("ledger", fingerprint("wrong-ledger"))):
            case()["receipts"][0][key] = value
        for state in ("conflict", "partial", "unknown", "unavailable"):
            case()["receipts"][0]["outcome"] = state
        case()["receipts"][0]["claim"]["keys"].pop()
        case()["receipts"][0]["claim"]["keys"].pop(0)
        case()["receipts"][0]["claim"]["keys"].append("span:extra")
        case()["receipts"][0]["claim"]["target"]["attempt"] += 1
        case()["receipts"][0]["claim"]["observationsDigest"] = fingerprint("other-observations")
        case()["request"]["nonce"] = fingerprint("next-invocation")
        case()["confirmed"]["readNs"] -= 2
        case()["confirmed"]["readNs"] -= 1
        row = case()
        row["confirmed"] = deepcopy(row["request"]["snapshot"])
        row["receipts"][0]["respondedNs"] = row["request"]["nowNs"]
        req = case()["request"]
        req["policy"]["observers"] = [fingerprint("replacement")]
        req["observerProofs"][0]["signer"] = fingerprint("replacement")
        row = case()
        for snap in (row["request"]["snapshot"], row["confirmed"]):
            snap["platform"]["candidateApprovals"][0]["review"]["reviewedNs"] -= 1
        case("run-cancelled")["confirmed"]["platform"]["cancelled"] = True
        case("independent-approval-missing")["confirmed"]["platform"]["candidateApprovals"] = []
        case("harness-approval-missing")["confirmed"]["platform"]["harnessApprovals"] = []
        case("candidate-identity-unconfirmed")["confirmed"]["platform"]["target"]["base"] = "8" * 40
        case("observer-trust-anchor-missing")["nowNs"] += 60_000_000_000
        case("stale:layout.checkout")["nowNs"] += 3_600_000_000_000

        for offset in range(0, len(controls), 6):
            batch = controls[offset:offset + 6]
            results = self.export([row for _, row in batch], "[for row in rows {#ResolveTrust(row)}]")
            for index, ((expected, _), result) in enumerate(zip(batch, results, strict=True), offset):
                with self.subTest(control=index, expected=expected):
                    self.assertEqual(result["decision"], "hold")
                    self.assertEqual(result["pilotDecision"], "hold")
                    self.assertIn(expected, result["reasons"])

    def test_another_attempt_cannot_reuse_spans_or_partially_consume_keys(self):
        first, retry = transaction(), transaction(attempt=2)
        claims = self.export([first, retry], "[for r in rows {#PlanTrust(r.request).claims[0]}]")
        self.assertNotEqual(claims[0]["keys"][0], claims[1]["keys"][0])
        self.assertEqual(claims[0]["keys"][1:], claims[1]["keys"][1:])
        with tempfile.TemporaryDirectory() as path:
            ledger = verify.ReplayLedger(Path(path) / "ledger.db")
            for row, claim, expected in zip((first, retry), claims, (True, False), strict=True):
                req = row["request"]
                self.assertEqual(claim["keys"], ledger.keys(req["target"], req["observations"]))
                self.assertIs(ledger.consume(req["target"], req["observations"], req["nowNs"]), expected)
            self.assertTrue(ledger.available(retry["request"]["target"], []))
        retry["receipts"][0]["outcome"] = "conflict"
        result = self.export(retry, "#ResolveTrust(rows)")
        self.assertEqual(result["reasons"], ["replay-not-excluded"])

    def test_required_fields_and_prohibition_of_inline_trust(self):
        for change in (lambda r: r["request"].update(trust=sample()["trust"]),
                       lambda r: r["request"]["observations"][0].update(approval=True),
                       lambda r: r["request"]["policy"].pop("ledgers"),
                       lambda r: r["receipts"][0].pop("atomic"),
                       lambda r: r.pop("confirmed")):
            row = transaction()
            change(row)
            with self.assertRaises(ValueError):
                generated.TrustResolution.model_validate(row)
            self.export(row, "#ResolveTrust(rows).decision", invalid=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--campaign":
        report = campaign()
        Path(sys.argv[2]).write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({key: {name: value for name, value in row.items() if name != "results"}
                          for key, row in report["profiles"].items()}, sort_keys=True))
        raise SystemExit(1 if any(row["mismatches"] for row in report["profiles"].values()) else 0)
    unittest.main()
