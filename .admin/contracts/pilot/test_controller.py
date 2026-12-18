"""Direct CUE boundary probes, independent of controller execution."""

import unittest
from copy import deepcopy

import controller as c


class Transitions(unittest.TestCase):
    def setUp(self):
        self.full = c.baseline()
        self.partial = deepcopy(self.full)
        for direction in ("forward", "reverse"):
            del self.partial[direction][-2:]
        self.request = self.bind(self.partial)
        self.plan = c._plan(self.request)
        self.assertEqual(self.plan["verdict"], "repair")
        self.assertEqual(len(self.plan["changes"]), 2)

    def bind(self, snapshot):
        return c._request(
            snapshot,
            c.evidence(),
            c.trusted(),
            c.Grant(source=c.trusted(), additions=self.full["forward"][-2:]),
        )

    def check(self, function, current, proposed):
        return c._call(
            f"#{function}(input.prior, input.current, input.proposed)",
            {"prior": self.request, "current": current, "proposed": proposed},
        )

    def test_tampered_plan(self):
        self.assertTrue(self.check("CheckPreconditions", self.request, self.plan))
        for changes in (
            [],
            self.plan["changes"][:1],
            self.plan["changes"][::-1],
            self.plan["changes"] * 2,
        ):
            altered = self.plan | {"changes": changes}
            self.assertFalse(self.check("CheckPreconditions", self.request, altered))

    def test_partial_execution(self):
        self.assertFalse(self.check("CheckProgress", self.request, self.plan))
        self.assertFalse(self.check("CheckProgress", self.bind(self.full), self.plan))
        observed = deepcopy(self.partial)
        observed["revision"] = "new"
        for direction in ("forward", "reverse"):
            observed[direction].append(self.plan["changes"][0])
        self.assertTrue(self.check("CheckProgress", self.bind(observed), self.plan))
        self.assertFalse(
            self.check("CheckPreconditions", self.bind(observed), self.plan)
        )

    def test_incomplete_and_unauthorized(self):
        bad = deepcopy(self.request)
        bad["snapshot"]["identity"]["issues"].clear()
        self.assertFalse(c._call("#ValidateDiscovery(input)", bad))
        for malformed in (bad, self.request | {"grants": []}):
            self.assertEqual(c._plan(malformed), {"verdict": "hold", "changes": []})

    def test_wire_injection(self):
        for value in ("true", True, 1, {"approved": True}):
            result = c.plan(
                self.partial,
                evidence=c.evidence(),
                trusted=c.trusted(),
                grant=value,
            )
            self.assertEqual(result, {"verdict": "hold", "changes": []})
        changed = c.evidence() | {"authorized": True}
        self.assertRaises(ValueError, c.observe, changed)

    def test_explicit_source_and_edge_scope(self):
        requested = self.plan["changes"]
        grant = {"source": c.trusted(), "additions": requested}
        for invalid in (
            [],
            [grant, grant],
            [grant | {"additions": []}],
            [grant | {"additions": requested[:1]}],
            [grant | {"additions": requested * 2}],
            [
                grant
                | {
                    "additions": requested
                    + [{"kind": "blocks", "source": 14, "target": 10}]
                }
            ],
            [grant | {"source": c.trusted() | {"project": "elsewhere"}}],
            [grant | {"source": c.trusted() | {"intent": "0" * 64}}],
        ):
            with self.subTest(grants=invalid):
                bad = self.request | {"grants": invalid}
                self.assertEqual(c._plan(bad), {"verdict": "hold", "changes": []})
                self.assertFalse(self.check("CheckPreconditions", bad, self.plan))
        # A different scope can independently authorize the same repair.
        # The pending plan must still be discarded when that scope changes.
        wider = grant | {"additions": self.full["forward"]}
        current = self.request | {"grants": [wider]}
        self.assertEqual(c._plan(current), self.plan)
        self.assertFalse(self.check("CheckPreconditions", current, self.plan))
        self.assertEqual(
            c.plan(self.full, evidence=c.evidence(), trusted=c.trusted()),
            {"verdict": "pass", "changes": []},
        )
