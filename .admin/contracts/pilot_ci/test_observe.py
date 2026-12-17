"""Offline observer orchestration with independent fake API and measurements."""

from contextlib import ExitStack, redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import build_tools
import observe
from test_verify import BASE, BASE_CHECKS, HEADS, TREES, otlp


REVISION = "7" * 40
NOW = 4_002_000_000_000
COUNTS = {"layout.tests": 10, "worktrees.tests": 14, "pilot.schema": 3}


class ObserverOrchestration(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.candidate = self.root / "candidate"
        self.candidate.mkdir()
        self.evidence = self.root / "untrusted-evidence"
        self.evidence.mkdir()
        self.args = SimpleNamespace(candidate=self.candidate, evidence=self.evidence, pr=15,
                                    base=BASE, head=HEADS[15], output=self.root / "decision.json")
        self.policy = json.loads((observe.HERE / "tools.json").read_text())
        self.toolchain = {
            "tools": {
                "python": {"version": "3.12.16", "sha256": "a" * 64},
                "cue": {"version": "cue version v0.18.0", "sha256": self.policy["cue"]["binarySha256"]},
                "packages": {"pydantic": {"version": "2.14.4"}},
            },
            "image": "sha256:" + "f" * 64,
            "lockDigest": "sha256:" + hashlib.sha256((observe.HERE / "requirements-schema.txt").read_bytes()).hexdigest(),
            "toolPolicyDigest": observe.digest_json(self.policy),
        }
        self.candidate_measurement = {"tree": TREES[15], "artifactDigest": "sha256:" + "b" * 64,
                                      "contractDigest": "sha256:" + "a" * 64}
        self.harness_measurement = {"tree": "8" * 40, "artifactDigest": "sha256:" + "d" * 64,
                                    "contractDigest": "sha256:" + "e" * 64}
        self.target = {
            "repository": "fatb4f/pinnacle-desktop", "pr": 15,
            "baseRef": "integration/pilot-reconciliation", "base": BASE,
            "headRef": "fragment/pilot-reconciliation/schema", "head": HEADS[15],
            "tree": TREES[15], "workflowRevision": REVISION, "runId": "9001", "attempt": 2,
            "mode": "hosted", "profile": "schema",
            "artifactDigest": self.candidate_measurement["artifactDigest"],
            "contractDigest": self.candidate_measurement["contractDigest"],
            "harnessDigest": self.harness_measurement["artifactDigest"],
            "toolchainDigest": observe.digest_json(self.toolchain),
        }
        self.results = [
            {"check": name, "passed": True, "reason": "completed", "exitCode": 0,
             "tests": COUNTS.get(name, 0), "startNs": NOW - 2_000_000_000,
             "endNs": NOW - 1_000_000_000, "logDigest": "sha256:" + "a" * 64}
            for name in BASE_CHECKS
        ]
        self.observations = [
            {"binding": deepcopy(self.target), "check": name, "traceId": "1" * 32,
             "spanId": f"{index:016x}", "startNs": NOW - 2_000_000_000,
             "endNs": NOW - 1_000_000_000, "status": 1, "passed": True}
            for index, name in enumerate(BASE_CHECKS, 1)
        ]
        self.snapshot = {"complete": True, "fixtureIntact": True, "head": HEADS[15],
                         "base": BASE, "tree": TREES[15], "approvals": [], "observedNs": NOW}
        self.platform = {
            "complete": True, "workflowRevision": REVISION,
            "workflowPath": ".github/workflows/pilot-hosted.yml", "event": "push",
            "headBranch": "ci/pilot-hosted-15", "cancelled": False,
            "jobs": [{"name": "Execute fixed schema profile", "conclusion": "success"}],
            "artifacts": [{"name": "pilot-15-9001-2", "expired": False, "id": 321,
                           "size_in_bytes": 4096, "digest": "sha256:" + "f" * 64}],
        }
        self.write_inputs()

    def write_inputs(self):
        for name, value in (("target.json", self.target), ("toolchain.json", self.toolchain),
                            ("results.json", self.results),
                            ("observations.otlp.json", otlp({"observations": self.observations}))):
            (self.evidence / name).write_text(json.dumps(value))

    def call(self, *, main=False, snapshot_error=None, measure_error=None):
        def measurement(root, head, base=None):
            if measure_error:
                raise measure_error
            if root == self.candidate:
                self.assertEqual((head, base), (HEADS[15], BASE))
                return self.candidate_measurement.copy()
            self.assertEqual(root, observe.HERE.parents[2])
            self.assertEqual((head, base), (REVISION, None))
            return self.harness_measurement.copy()

        def api_run(repository, run_id, attempt):
            self.assertEqual(repository, "fatb4f/pinnacle-desktop")
            self.assertIs(type(run_id), int)
            self.assertEqual((run_id, attempt), (9001, 2))
            return deepcopy(self.platform)

        with ExitStack() as stack:
            stack.enter_context(patch.dict("os.environ", {"GITHUB_SHA": REVISION,
                                                          "GITHUB_RUN_ID": "9001",
                                                          "GITHUB_RUN_ATTEMPT": "2"}, clear=True))
            stack.enter_context(patch.object(observe, "measure_checkout", side_effect=measurement))
            stack.enter_context(patch.object(observe, "git", return_value=REVISION))
            stack.enter_context(patch.object(observe, "read_snapshot", side_effect=snapshot_error,
                                             return_value=deepcopy(self.snapshot)))
            stack.enter_context(patch.object(observe, "read_run", side_effect=api_run))
            stack.enter_context(patch.object(observe.time, "time_ns", return_value=NOW))
            output = stack.enter_context(redirect_stdout(io.StringIO()))
            if main:
                stack.enter_context(patch("sys.argv", ["observe.py", "--candidate", str(self.candidate),
                                                       "--evidence", str(self.evidence), "--pr", "15",
                                                       "--head", HEADS[15], "--base", BASE,
                                                       "--output", str(self.args.output)]))
                status = observe.main()
            else:
                status = observe.observe(self.args)
        self.assertEqual(status, 1)
        self.assertTrue(self.args.output.is_file(), output.getvalue())
        self.assertEqual(self.args.output.stat().st_mode & 0o777, 0o600)
        return json.loads(self.args.output.read_text()), output.getvalue()

    def assert_gap(self, summary, reason):
        self.assertEqual(summary["hostedDecision"]["decision"], "hold")
        self.assertEqual(summary["hostedDecision"]["pilotDecision"], "hold")
        self.assertIn(reason, summary["hostedDecision"]["reasons"])

    def test_complete_current_evidence_is_consistent_but_untrusted(self):
        summary, _ = self.call()
        self.assertTrue(summary["consistency"]["consistent"])
        self.assertEqual(len(summary["consistency"]["required"]), 12)
        self.assert_gap(summary, "observer-trust-anchor-missing")
        self.assert_gap(summary, "independent-approval-missing")
        self.assert_gap(summary, "harness-approval-missing")
        self.assertEqual(summary["observerAnchor"], "not-commissioned")

    def test_candidate_bytes_or_harness_digest_changed(self):
        for measurement in (self.candidate_measurement, self.harness_measurement):
            with self.subTest(measurement=measurement):
                saved = measurement["artifactDigest"]
                measurement["artifactDigest"] = "sha256:" + "9" * 64
                summary, _ = self.call()
                self.assert_gap(summary, "uploaded-target-mismatch")
                self.assertFalse(summary["consistency"]["consistent"])
                self.args.output.unlink()
                measurement["artifactDigest"] = saved

    def test_head_or_base_changed_on_fresh_platform_read(self):
        for field in ("head", "base", "tree"):
            with self.subTest(field=field):
                saved = self.snapshot[field]
                self.snapshot[field] = "9" * 40
                summary, _ = self.call()
                self.assert_gap(summary, "candidate-identity-unconfirmed")
                self.args.output.unlink()
                self.snapshot[field] = saved

    def test_uploaded_target_cannot_select_a_new_identity(self):
        self.target["head"] = "9" * 40
        self.target["pr"] = 17
        self.write_inputs()
        summary, _ = self.call()
        self.assert_gap(summary, "uploaded-target-mismatch")
        self.assertEqual(summary["consistency"]["required"], list(BASE_CHECKS))

    def test_missing_duplicate_or_incorrect_test_result_holds(self):
        good = deepcopy(self.results)
        for name, mutation in (
            ("missing", lambda: self.results.pop()),
            ("duplicate", lambda: self.results.append(deepcopy(self.results[0]))),
            ("wrong-count", lambda: self.results[-1].update(tests=0)),
            ("failed", lambda: self.results[-1].update(passed=False)),
            ("nonzero-exit", lambda: self.results[-1].update(exitCode=1)),
            ("boolean-exit", lambda: self.results[-1].update(exitCode=False)),
            ("boolean-count", lambda: self.results[0].update(tests=False)),
        ):
            with self.subTest(case=name):
                self.results = deepcopy(good)
                mutation()
                self.write_inputs()
                summary, _ = self.call()
                self.assert_gap(summary, "required-result-missing-or-failed")
                self.args.output.unlink()

    def test_result_and_span_timing_must_agree(self):
        self.results[0]["endNs"] += 1
        self.write_inputs()
        summary, _ = self.call()
        self.assert_gap(summary, "result-observation-mismatch")

    def test_toolchain_lock_versions_image_and_policy_are_checked(self):
        good = deepcopy(self.toolchain)
        for name, mutation in (
            ("python", lambda: self.toolchain["tools"]["python"].update(version="3.11.0")),
            ("cue", lambda: self.toolchain["tools"]["cue"].update(sha256="9" * 64)),
            ("pydantic", lambda: self.toolchain["tools"]["packages"]["pydantic"].update(version="1.0.0")),
            ("policy", lambda: self.toolchain.update(toolPolicyDigest="sha256:" + "9" * 64)),
            ("lock", lambda: self.toolchain.update(lockDigest="sha256:" + "9" * 64)),
            ("image", lambda: self.toolchain.update(image="python:latest")),
        ):
            with self.subTest(case=name):
                self.toolchain = deepcopy(good)
                mutation()
                self.write_inputs()
                summary, _ = self.call()
                self.assert_gap(summary, "toolchain-policy-mismatch")
                self.args.output.unlink()

    def test_workflow_path_event_and_branch_cannot_be_substituted(self):
        for field, bad in (("workflowRevision", "9" * 40), ("workflowPath", ".github/workflows/tree.yml"),
                           ("event", "pull_request_target"), ("headBranch", "main")):
            with self.subTest(field=field):
                saved = self.platform[field]
                self.platform[field] = bad
                summary, _ = self.call()
                self.assert_gap(summary, "workflow-provenance-unverified")
                self.args.output.unlink()
                self.platform[field] = saved

    def test_artifact_record_must_match_exact_attempt(self):
        good = deepcopy(self.platform["artifacts"])
        for name, mutation in (
            ("missing", lambda: self.platform.update(artifacts=[])),
            ("duplicate", lambda: self.platform["artifacts"].append(deepcopy(good[0]))),
            ("prior-attempt", lambda: self.platform["artifacts"][0].update(name="pilot-15-9001-1")),
            ("expired", lambda: self.platform["artifacts"][0].update(expired=True)),
            ("unsigned-digest", lambda: self.platform["artifacts"][0].update(digest="")),
        ):
            with self.subTest(case=name):
                self.platform["artifacts"] = deepcopy(good)
                mutation()
                summary, _ = self.call()
                self.assert_gap(summary, "artifact-provenance-mismatch")
                self.args.output.unlink()

    def test_incomplete_discovery_holds(self):
        self.snapshot["complete"] = False
        summary, _ = self.call()
        self.assert_gap(summary, "discovery-incomplete")

    def test_cancellation_and_failed_executor_hold(self):
        self.platform["cancelled"] = True
        self.platform["jobs"][0]["conclusion"] = "cancelled"
        summary, _ = self.call()
        self.assert_gap(summary, "run-cancelled")
        self.assert_gap(summary, "executor-job-not-successful")

    def test_observer_outage_saves_hold_without_private_error_text(self):
        summary, output = self.call(main=True, snapshot_error=RuntimeError("private-token-never-print"))
        self.assertEqual(summary["hostedDecision"]["decision"], "hold")
        self.assertNotIn("private-token-never-print", output + json.dumps(summary))

    def test_missing_artifact_saves_an_explicit_hold(self):
        (self.evidence / "observations.otlp.json").unlink()
        summary, _ = self.call(main=True)
        self.assertEqual(summary["hostedDecision"]["decision"], "hold")

    def test_changed_checkout_measurement_fails_closed(self):
        summary, output = self.call(main=True, measure_error=ValueError("candidate working bytes differ"))
        self.assertEqual(summary["hostedDecision"]["decision"], "hold")
        self.assertNotIn("candidate working bytes differ", output)


class VerifiedToolPreparation(unittest.TestCase):
    def archive(self, kind=tarfile.REGTYPE, binary=b"synthetic-tool-bytes"):
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode="w:gz") as tar:
            entry = tarfile.TarInfo("cue")
            entry.type = kind
            entry.size = len(binary) if kind == tarfile.REGTYPE else 0
            if kind != tarfile.REGTYPE:
                entry.linkname = "/unsafe"
            tar.addfile(entry, io.BytesIO(binary) if kind == tarfile.REGTYPE else None)
        return output.getvalue()

    def prepare(self, *, kind=tarfile.REGTYPE, changed_archive=False, changed_binary=False, mutable_image=False):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            trusted = root / "trusted"
            trusted.mkdir()
            output = root / "context"
            output.mkdir()
            archive = self.archive(kind)
            policy = {"python": {"image": "python:3.12.16@sha256:" + "f" * 64},
                      "cue": {"url": "https://github.com/cue-lang/cue/releases/download/v0.18.0/cue.tar.gz",
                              "archiveSha256": hashlib.sha256(archive).hexdigest(),
                              "binarySha256": hashlib.sha256(b"synthetic-tool-bytes").hexdigest()}}
            if changed_archive:
                policy["cue"]["archiveSha256"] = "0" * 64
            if changed_binary:
                policy["cue"]["binarySha256"] = "0" * 64
            if mutable_image:
                policy["python"]["image"] = "python:latest"
            (trusted / "tools.json").write_text(json.dumps(policy))
            (trusted / "requirements-schema.txt").write_text("reviewed hash-locked requirements\n")
            (trusted / "probe_tools.py").write_text("# reviewed tool probe\n")
            with patch.object(build_tools, "HERE", trusted), patch.object(
                build_tools.urllib.request, "urlopen", return_value=io.BytesIO(archive)
            ):
                build_tools.prepare(output)
            return {path.name: path.read_bytes() for path in output.iterdir()}

    def test_verified_archive_builds_only_trusted_context(self):
        files = self.prepare()
        self.assertEqual(set(files), {"cue.tar.gz", "cue", "requirements-schema.txt", "probe_tools.py", "Dockerfile"})
        dockerfile = files["Dockerfile"].decode()
        self.assertIn("@sha256:" + "f" * 64, dockerfile)
        self.assertIn("--require-hashes", dockerfile)
        self.assertIn("USER 65534:65534", dockerfile)
        self.assertNotIn("candidate", dockerfile)

    def test_bad_archive_or_binary_digest_is_rejected(self):
        for options in ({"changed_archive": True}, {"changed_binary": True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.prepare(**options)

    def test_symlink_tool_and_mutable_image_are_rejected(self):
        for options in ({"kind": tarfile.SYMTYPE}, {"mutable_image": True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.prepare(**options)


if __name__ == "__main__":
    unittest.main()
