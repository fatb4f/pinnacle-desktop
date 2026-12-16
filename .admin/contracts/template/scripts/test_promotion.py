"""Promotion behavior with actual offline spans and isolated input mutations."""
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from project import cue
from promotion import ARTIFACT, EXAMPLE, decide, demo, evaluate, normalize, unique


class Promotion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.target, cls.batch = demo()
        cls.raw = json.dumps(cls.batch).encode()
        cls.spec = json.loads(cue("export", ".", "-e", "#Architecture", cwd=EXAMPLE))
        cls.receipt = evaluate(EXAMPLE, ARTIFACT, cls.target, cls.raw)

    def setUp(self):
        self.r = copy.deepcopy(self.receipt["review"])
        self.spans = self.r["spans"]
        self.first = self.spans[0]

    def hold(self, reason):
        result = decide(self.spec, self.r)
        self.assertEqual(result["decision"], "hold")
        self.assertIn(reason, result["reasons"])

    def invalid(self):
        with self.assertRaises(subprocess.CalledProcessError):
            decide(self.spec, self.r)

    def test_positive(self):
        self.assertEqual(self.receipt["verdict"]["decision"], "eligible")
        self.assertEqual(len(self.spans), 3)

    def test_freshness_boundary(self):
        self.r["nowNs"] = self.first["startNs"] + 300_000_000_000
        self.assertEqual(decide(self.spec, self.r)["decision"], "eligible")
        self.r["nowNs"] += 1
        self.hold("stale:nominal")

    def test_missing_all(self):
        self.spans.clear()
        self.hold("missing:nominal")

    def test_missing_one(self):
        self.spans.pop()
        self.hold("missing:upper")

    def test_unsuccessful_check(self):
        self.first["passed"] = False
        self.hold("failed:nominal")

    def test_unset_status(self):
        self.first["status"] = 0
        self.hold("failed:nominal")

    def test_error_status(self):
        self.first["status"] = 2
        self.hold("failed:nominal")

    def test_future(self):
        self.first["endNs"] = self.r["nowNs"] + 1
        self.hold("invalid-time:nominal")

    def test_reverse_time(self):
        self.first["endNs"] = self.first["startNs"] - 1
        self.hold("invalid-time:nominal")

    def test_reused_span(self):
        self.first.update({k: self.spans[1][k] for k in ("spanId", "traceId")})
        self.hold("duplicate-span")

    def test_duplicate_check(self):
        self.spans.append(dict(self.first, spanId="a"*16))
        self.hold("duplicate-check")

    def test_unexpected(self):
        self.first["check"] = "other"
        self.hold("unexpected:other")

    def test_replayed_run(self):
        self.first["binding"]["runId"] = "other"
        self.hold("wrong-binding:nominal")

    def test_wrong_artifact(self):
        self.first["binding"]["artifactDigest"] = "sha256:" + "a"*64
        self.hold("wrong-binding:nominal")

    def test_changed_source(self):
        self.r["measured"]["contractDigest"] = "sha256:" + "a"*64
        self.hold("contract-drift")

    def test_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "changed.py"
            candidate.write_bytes(ARTIFACT.read_bytes() + b"\n")
            result = evaluate(EXAMPLE, candidate, self.target, self.raw)
            self.assertIn("artifact-drift", result["verdict"]["reasons"])

    def test_wrong_package(self):
        self.r["target"]["packageName"] = "other"
        self.hold("package-mismatch")

    def test_zero_trace(self):
        self.first["traceId"] = "0"*32
        self.invalid()

    def test_missing_binding(self):
        del self.first["binding"]["runId"]
        self.invalid()

    def test_undeclared_evidence(self):
        self.first["override"] = True
        self.invalid()

    def test_unknown_function(self):
        self.r["target"]["symbol"] = "#Unknown"
        self.invalid()

    def test_unconfigured_function(self):
        self.r["target"].update(packageName="template", symbol="#Build")
        with self.assertRaises(subprocess.CalledProcessError):
            decide(json.loads(cue("export", ".", "-e", "#Architecture")), self.r)

    def test_injected_decision(self):
        self.r["decision"] = "eligible"
        self.invalid()

    def test_ambiguous_attribute(self):
        batch = copy.deepcopy(self.batch)
        attrs = batch["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"]
        attrs.append(attrs[0])
        with self.assertRaises(ValueError):
            normalize(batch)

    def test_duplicate_json(self):
        with self.assertRaises(ValueError):
            json.loads('{"passed":false,"passed":true}', object_pairs_hook=unique)


if __name__ == "__main__":
    unittest.main()
