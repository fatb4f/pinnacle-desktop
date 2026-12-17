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

    def test_discovery_page_chain_and_identity(self):
        def call(name, data):
            return json.loads(
                subprocess.check_output(
                    [
                        "cue",
                        "export",
                        ".",
                        "-l",
                        '"input"',
                        "json:",
                        "-",
                        "-e",
                        f"#{name}(input)",
                    ],
                    cwd=Path(__file__).parent,
                    input=json.dumps(data).encode(),
                )
            )

        source = {
            "thread": "sample",
            "project": "host",
            "title": "Host | Pilot | Governance",
            "complete": True,
            "matches": 1,
            "turns": 1,
            "status": "completed",
            "messages": [
                {"id": "u", "role": "user", "digest": "1" * 64},
                {"id": "a", "role": "assistant", "digest": "2" * 64},
            ],
            "intent": "3" * 64,
        }
        first = {"cursor": "", "next": "second", "ids": ["u"]}
        last = {"cursor": "second", "next": "", "ids": ["a"]}
        request = {
            "snapshot": {
                "complete": True,
                "errors": [],
                "revision": "r",
                "identity": self.data["ids"],
                "forward": [],
                "reverse": [],
            },
            "trusted": source,
            "observed": source,
            "pages": [first, last],
            "grants": [],
        }
        self.assertTrue(call("ValidateDiscovery", request))
        self.assertTrue(call("ValidateIdentity", request))
        for pages in (
            [],
            [first],
            [last],
            [first, last | {"next": "third"}],
            [first, last | {"cursor": "gap"}],
            [first, last | {"ids": ["u"]}],
            [first | {"next": ""}, last | {"cursor": ""}],
        ):
            with self.subTest(pages=pages):
                self.assertFalse(call("ValidateDiscovery", request | {"pages": pages}))
        for key in ("thread", "project"):
            bad = source | {key: "\u200b\u00a0"}
            self.assertFalse(
                call("ValidateIdentity", request | {"trusted": bad, "observed": bad})
            )
        snapshot = request["snapshot"] | {"revision": "\x00"}
        self.assertFalse(call("ValidateDiscovery", request | {"snapshot": snapshot}))


if __name__ == "__main__":
    unittest.main()
