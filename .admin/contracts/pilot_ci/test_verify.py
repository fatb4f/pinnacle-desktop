"""Independently authored verifier controls; all observations here are synthetic."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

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
            input=json.dumps([row[1] for row in controls]), text=True, capture_output=True,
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
                                 text=True, capture_output=True)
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
            public.mkdir(mode=0o755)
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
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)["decision"], "hold")
            for extra in (["--authenticated-external"], ["--trust", "true"], ["--now", "1"]):
                rejected = subprocess.run([sys.executable, "-IB", verify.__file__, str(root / "target.json"),
                                           str(root / "otlp.json"), str(root / "measured.json"), *extra],
                                          capture_output=True, text=True)
                self.assertEqual(rejected.returncode, 2, rejected.stdout + rejected.stderr)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--campaign":
        report = campaign()
        Path(sys.argv[2]).write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({key: {name: value for name, value in row.items() if name != "results"}
                          for key, row in report["profiles"].items()}, sort_keys=True))
        raise SystemExit(1 if any(row["mismatches"] for row in report["profiles"].values()) else 0)
    unittest.main()
