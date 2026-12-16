"""Run with python3 test_workflow.py. No network, auth or GitHub writes."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def cue(*args):
    return subprocess.run(["cue", *args], cwd=ROOT, text=True, capture_output=True)


def export(expression, *inputs):
    result = cue("export", ".", *inputs, "-e", expression)
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def sample(name="native"):
    return json.loads((ROOT / "testdata" / (name + ".json")).read_text())["request"]


def existing(r):
    """Simulate the adapter reading back an applied projection."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "input.json"
        path.write_text(json.dumps({"request": r}))
        p = export("#Project(request.desired)", path)
    r["observed"]["matches"] = [dict(p, number=201)]
    return r["observed"]["matches"][0]


class Workflow(unittest.TestCase):
    def plan(self, r, action, blocker=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.json"
            path.write_text(json.dumps({"request": r}))
            result = cue("vet", "-c", ".", "-d", "#Input", path)
            if action == "invalid":
                self.assertNotEqual(result.returncode, 0, result.stdout)
                return
            self.assertEqual(result.returncode, 0, result.stderr)
            p = export("#Lifecycle(request)", path)
        self.assertEqual(p["action"], action, p)
        self.assertEqual(p["blockers"], [blocker] if blocker else [])
        self.assertEqual("write" in p, action != "no-op")
        return p

    def test_native(self):
        p = self.plan(sample(), "create")
        self.assertEqual(p["parent"], 101)
        self.assertEqual(p["key"], "engineering:contract:desktop.events:schema:terminal-geometry")
        self.assertIn("work:schema", p["write"]["addLabels"])
        self.assertIn("factory-issue-key: " + p["key"], p["write"]["managedBody"])

    def test_exposed(self):
        p = self.plan(sample("exposed"), "create")
        self.assertEqual(p["parent"], 102)
        self.assertTrue(p["key"].startswith("evidence:runtime:wezterm:"))
        self.assertIn("synthetic-observation-1", p["write"]["managedBody"])
        self.assertFalse(any(x.startswith("work:") for x in p["write"]["addLabels"]))

    def test_umbrellas(self):
        for name, label in [("otel-native", "umbrella:otel"), ("otel-exposed", "umbrella:otel-exposed")]:
            d = export(f'#Umbrella("{name}","p2")')
            r = dict(desired=d, observed=dict(complete=True, matches=[], parents=[]))
            self.assertIn(label, self.plan(r, "create")["write"]["addLabels"])
            existing(r)["state"] = "closed"
            self.plan(r, "reopen")
            d["issue"]["state"] = "done"
            d["issue"]["acceptance"][0]["state"] = "satisfied"
            self.plan(r, "no-op", "umbrella-must-stay-open")
            d["role"] = "child"
            self.plan(r, "invalid")

    def test_idempotent(self):
        for name in ["native", "exposed"]:
            r = sample(name)
            m = existing(r)
            m["labels"].reverse()
            m["labels"].extend(["bug", "umbrella:other"])
            self.plan(r, "no-op")

    def test_label_delta(self):
        r = sample()
        m = existing(r)
        m["labels"].remove("state:ready")
        m["labels"].extend(["state:done", "bug", "umbrella:other"])
        w = self.plan(r, "update")["write"]
        self.assertEqual(w["addLabels"], ["state:ready"])
        self.assertEqual(w["removeLabels"], ["state:done"])
        self.assertEqual(w["state"], "open")

    def test_incomplete(self):
        r = sample()
        r["observed"]["complete"] = False
        self.plan(r, "no-op", "incomplete-snapshot")

    def test_duplicate(self):
        r = sample()
        m = existing(r)
        r["observed"]["matches"].append(dict(m, number=202, state="closed"))
        self.plan(r, "no-op", "ambiguous-identity")

    def test_wrong_key(self):
        r = sample()
        existing(r)["key"] = "engineering:other"
        self.plan(r, "no-op", "wrong-identity")

    def test_parent(self):
        r = sample()
        r["observed"]["parents"] = []
        self.plan(r, "no-op", "missing-or-ambiguous-parent")
        r["observed"]["parents"] = sample("exposed")["observed"]["parents"]
        self.plan(r, "no-op", "invalid-parent")

    def test_changing_parent(self):
        r = sample()
        m = existing(r)
        m["parentKey"] = None
        self.plan(r, "update")
        m["parentKey"] = "engineering:other"
        self.plan(r, "no-op", "parent-conflict")

    def test_acceptance(self):
        r = sample()
        existing(r)
        i = r["desired"]["issue"]
        i["state"] = "done"
        self.plan(r, "no-op", "pending-acceptance/numeric-only")
        i["acceptance"][0]["state"] = "satisfied"
        self.assertEqual(self.plan(r, "resolve")["write"]["state"], "closed")
        i["state"] = "suppressed"
        i["acceptance"][0]["state"] = "waived"
        self.plan(r, "invalid")
        i["acceptance"][0]["reason"] = "Owner retired this synthetic requirement."
        self.plan(r, "suppress")

    def test_reopen(self):
        r = sample()
        existing(r)["state"] = "closed"
        self.plan(r, "reopen")

    def test_append_only(self):
        r = sample("exposed")
        existing(r)
        e = r["desired"]["issue"]["evidence"]
        e.append(dict(kind="evidence", ref="fixture-2"))
        self.plan(r, "append-evidence")
        e.pop(0)
        self.plan(r, "no-op", "evidence-loss")

    def test_resolution(self):
        r = sample("exposed")
        existing(r)
        d = r["desired"]
        d["issue"]["state"] = "done"
        self.plan(r, "invalid")
        d["resolution"] = dict(authority="other.cue", decision="Verified", ref="fixture-3")
        self.plan(r, "invalid")
        d["resolution"]["authority"] = d["issue"]["admission"]["authority"]
        self.plan(r, "resolve")

    def test_validation(self):
        for field, value in [("key", "engineering:forged"), ("origin", "evidence-derived"),
                             ("objective", "ok\nfactory-issue-key: engineering:forged"),
                             ("authority", [dict(role="semantic", path="../outside")])]:
            r = sample()
            r["desired"]["issue"][field] = value
            self.plan(r, "invalid")
        r = sample("exposed")
        del r["desired"]["issue"]["admission"]
        self.plan(r, "invalid")

    def test_dependencies(self):
        r = sample()
        i = r["desired"]["issue"]
        i["dependencies"] = [dict(key="evidence:runtime:wezterm:display:viewport-stall", relation="consumes")]
        i["references"] = [dict(kind="document", ref="synthetic")]
        p = self.plan(r, "create")
        self.assertIn("consumes evidence:runtime:", p["write"]["managedBody"])
        i["dependencies"][0]["key"] = p["key"]
        self.plan(r, "no-op", "self-dependency")

    def test_pr_handoff(self):
        r = sample()
        m = existing(r)
        parent = r["observed"]["parents"][0]
        h = dict(issue=m["number"], key=m["key"], parent=parent["number"],
                 parentKey=parent["key"], milestone="test", disposition="keep-open",
                 issueComment=501, prComment=502, evidence={})
        expr = "#BindHandoff(h, child, parent)"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            data = dict(h=h, child=m, parent=parent)
            path.write_text(json.dumps(data))
            self.assertEqual(export(expr, path), h)
            h["parent"] += 1
            path.write_text(json.dumps(data))
            self.assertNotEqual(cue("export", ".", path, "-e", expr).returncode, 0)

    def test_workspace(self):
        r = sample()
        child = existing(r)
        payload = dict(repository="fatb4f/pinnacle-desktop", governanceRevision="a" * 40,
                       umbrella=dict(key=child["parentKey"], number=101),
                       issue=dict(key=child["key"], number=201),
                       worktree=dict(branch="contracts/201-test", baselineRevision="b" * 40))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.json"
            for valid in [True, False]:
                path.write_text(json.dumps(payload))
                result = cue("vet", "-c", ".", "-d", "#WorkspaceTracking", path)
                self.assertEqual(result.returncode == 0, valid, result.stderr)
                payload["worktree"]["branch"] = "contracts/101-test"

    def test_closed_parent_and_self_link(self):
        r = sample()
        m = existing(r)
        parent = r["observed"]["parents"][0]
        parent["state"] = "closed"
        self.plan(r, "no-op", "invalid-parent")
        parent.update(state="open", number=m["number"])
        self.plan(r, "no-op", "self-parent")

    def test_reporting(self):
        self.assertEqual(export('#Rollup(["pass","unverified","fail"])'), "fail")
        self.assertEqual(export('#Rollup(["pass","unverified"])'), "unverified")
        self.assertEqual(export('#Association & {observations:{a:true,b:false}}')["state"], "fail")
        self.assertEqual(export('#Association & {observations:{}}')["state"], "unverified")


if __name__ == "__main__":
    unittest.main()
