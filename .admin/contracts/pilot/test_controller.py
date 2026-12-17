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
        return c._request(snapshot, c.evidence(), c.trusted(), True)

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
        for malformed in (bad, self.request | {"authorized": False}):
            self.assertEqual(c._plan(malformed), {"verdict": "hold", "changes": []})

    def test_wire_injection(self):
        for value in ("true", 1, {"approved": True}):
            result = c.plan(
                self.partial,
                evidence=c.evidence(),
                trusted=c.trusted(),
                authorized=value,
            )
            self.assertEqual(result, {"verdict": "hold", "changes": []})
        changed = c.evidence() | {"authorized": True}
        self.assertRaises(ValueError, c.observe, changed)
