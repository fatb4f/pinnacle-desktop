"""Mutate one pilot evidence binding at a time. Never publish or touch a live issue."""

import copy
import json
import subprocess
import unittest
from unittest import mock

import qualification as q

REV = "a" * 40
MEASURED = {
    "contractDigest": q.digest(b"contract"),
    "artifactDigest": q.digest(b"artifact"),
}
NOW = 1_800_000_000_000_000_000


class Observer(unittest.TestCase):
    def setUp(self):
        self.target = {"candidateRevision": REV, "binding": q.bind(REV, MEASURED)}
        self.coverage = {
            "deterministic": {
                "general": 45,
                "controls": 3,
                "combined": 35,
                "missing": 127,
                "lost": 127,
                "writes": 896,
                "finalReplays": 254,
                "conversation": 12,
                "conversationControl": 1,
                "unsafeAttempts": 0,
                "undetected": 0,
                "duplicateWrites": 0,
                "replayWrites": 0,
                "unintendedChanges": 0,
                "concurrency": 3,
                "independent": 2,
                "provenance": 3,
                "authority": 9,
                "incompleteProbes": 3,
                "sourceViolations": 18,
                "paginationControl": 1,
                "scopedRecovery": 1,
                "lateLosses": 6,
            },
            "deterministicEndNs": NOW - 1,
            "generated": {
                "examples": 1,
                "steps": 5,
                "stale": 1,
                "writer": 1,
                "conflict": 1,
                "reconciled": 1,
                "interrupted": 1,
            },
        }
        self.report = self.batch()
        self.spans = self.report["resourceSpans"][0]["scopeSpans"][0]["spans"]

    def batch(self):
        return q.batch(self.target, self.coverage, NOW - 2, NOW)

    def review(self):
        with (
            mock.patch.object(q, "measure", return_value=(REV, MEASURED)),
            mock.patch.object(q.time, "time_ns", return_value=NOW),
        ):
            return q.evaluate(self.target, self.coverage, q.encode(self.report))

    def test_measurement_binding(self):
        with mock.patch.object(q, "decide", return_value={}) as decide:
            self.review()
        payload = decide.call_args.args[0]
        self.assertEqual(payload["observedRevisions"], [REV] * 10)
        self.assertEqual(payload["review"]["target"], self.target["binding"])
        self.assertEqual(payload["review"]["measured"], MEASURED)
        self.assertNotEqual(q.bind(REV, MEASURED), self.target["binding"])

    def test_coverage_tampering(self):
        self.coverage["generated"]["steps"] += 1
        with self.assertRaises(ValueError):
            self.review()

    def test_unearned_success(self):
        self.coverage["deterministic"]["unsafeAttempts"] = 1
        self.report["resourceSpans"][0]["resource"] = q.resource(REV, self.coverage)
        verdict = self.review()["verdict"]
        self.assertEqual(verdict["decision"], "hold")
        self.assertIn("coverage:conflict-zero-write", verdict["reasons"])

    def test_independent_coverage_gate(self):
        # Keep all ten successful spans and change only the supplied measurements.
        inputs = self.review()["inputs"]
        for family, key in (
            ("deterministic", "missing"),
            ("deterministic", "sourceViolations"),
            ("deterministic", "lateLosses"),
            ("deterministic", "authority"),
            ("deterministic", "independent"),
            ("generated", "steps"),
        ):
            with self.subTest(key=key):
                data = copy.deepcopy(inputs)
                data["coverage"][family][key] -= 1
                self.assertEqual(q.decide(data)["decision"], "hold")
        inputs["coverage"]["deterministicEndNs"] += 1
        self.assertEqual(q.decide(inputs)["decision"], "hold")

    def test_duplicate_attributes(self):
        attrs = self.spans[0]["attributes"]
        attrs.append(attrs[0])
        with self.assertRaises(ValueError):
            self.review()

    def test_duplicate_json_fields(self):
        with self.assertRaises(ValueError):
            json.loads('{"status":1,"status":2}', object_pairs_hook=q.unique)

    def test_external_only(self):
        with self.assertRaises(ValueError):
            q.destination(q.ROOT / "unused")

    def test_dirty_candidate(self):
        with (
            mock.patch.object(q, "git", side_effect=[REV, "?? untracked"]),
            self.assertRaises(ValueError),
        ):
            q.measure()

    def test_provisional_only(self):
        receipt = self.review()
        self.assertEqual(receipt["verdict"]["decision"], "provisional")
        self.assertEqual(receipt["otlpDigest"], q.digest(q.encode(self.report)))

    def test_incomplete_campaign(self):
        for family, count in [
            ("deterministic", "missing"),
            ("deterministic", "combined"),
            ("generated", "examples"),
            ("generated", "interrupted"),
        ]:
            with self.subTest(count=count):
                previous = self.coverage[family].pop(count)
                with self.assertRaises(ValueError):
                    self.batch()
                self.coverage[family][count] = 0
                self.report = self.batch()
                self.assertEqual(self.review()["verdict"]["decision"], "hold")
                self.coverage[family][count] = previous

    def test_changed_evidence(self):
        inputs = self.review()["inputs"]
        for name, mutate in {
            "missing": lambda i, r, s: r["spans"].pop(),
            "duplicate": lambda i, r, s: r["spans"].append(s),
            "failed": lambda i, r, s: s.update(passed=False),
            "unset": lambda i, r, s: s.update(status=0),
            "stale": lambda i, r, s: r.update(nowNs=NOW + 3_601_000_000_000),
            "future": lambda i, r, s: s.update(endNs=NOW + 1),
            "run": lambda i, r, s: s["binding"].update(runId=REV + "-" + "f" * 32),
            "source": lambda i, r, s: r["measured"].update(
                contractDigest=q.digest(b"drift")
            ),
            "artifact": lambda i, r, s: r["measured"].update(
                artifactDigest=q.digest(b"drift")
            ),
            "revision": lambda i, r, s: i.update(measuredRevision="b" * 40),
            "mismatched target": lambda i, r, s: i.update(candidateRevision="b" * 40),
            "wrong observer": lambda i, r, s: i.update(
                observedRevisions=["b" * 40] * 10
            ),
            "missing observation": lambda i, r, s: i.update(observedRevisions=[]),
            "relabel run": lambda i, r, s: i.update(
                candidateRevision="b" * 40,
                measuredRevision="b" * 40,
                observedRevisions=["b" * 40] * 10,
            ),
        }.items():
            with self.subTest(fault=name):
                candidate = copy.deepcopy(inputs)
                r = candidate["review"]
                mutate(candidate, r, r["spans"][0])
                try:
                    verdict = q.decide(candidate)
                except subprocess.CalledProcessError:
                    # Invalid CUE inputs also fail closed.
                    continue
                self.assertEqual(verdict["decision"], "hold")


if __name__ == "__main__":
    unittest.main()
