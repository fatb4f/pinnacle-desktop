"""Projection and closed input checks. No credentials or provider required."""

import json
import subprocess
import unittest
from pathlib import Path

from pydantic import ValidationError

from generated import Edge, Identity, Snapshot


class Schema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(
            subprocess.check_output(
                ["cue", "export", ".", "-e", "{ids:pins, links:edges}"],
                cwd=Path(__file__).parent,
            )
        )

    def test_public_inventory(self):
        pins = Identity.model_validate(self.data["ids"])
        self.assertEqual([i.number for i in pins.issues], [10, 11, 12, 13, 14])
        self.assertEqual(len({i.id for i in pins.issues}), 5)
        self.assertEqual(len({i.node for i in pins.issues}), 5)
        self.assertEqual(len({i.id for i in pins.labels}), 6)
        self.assertEqual(pins.milestones[0].members, [11, 12, 13, 14])
        self.assertEqual(len(self.data["links"]), 7)

    def test_closed_wire_types(self):
        links = self.data["links"]
        state = {
            "complete": True,
            "errors": [],
            "revision": "r",
            "identity": self.data["ids"],
            "forward": links,
            "reverse": links,
        }
        self.assertEqual(Snapshot.model_validate(state).model_dump(), state)
        for defect in ({"complete": 1}, {"complete": "false"}, {"apply": True}):
            with self.assertRaises(ValidationError):
                Snapshot.model_validate(state | defect)
        for defect in ({"kind": "delete"}, {"source": "12"}, {"target": True}):
            with self.assertRaises(ValidationError):
                Edge.model_validate(links[0] | defect)


if __name__ == "__main__":
    unittest.main()
