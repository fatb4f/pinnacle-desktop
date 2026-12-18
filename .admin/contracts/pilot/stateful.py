"""Hypothesis sequences over the same offline pilot used by regressions.py."""

import json
from collections import Counter
from copy import deepcopy
from tempfile import TemporaryDirectory

from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    rule,
    run_state_machine_as_test,
)

from controller import evidence, plan, trusted
from regressions import EDGES, Memory, approval, change, check, edge, hold, normalized


def generated():
    coverage = Counter()
    indices = st.integers(min_value=0, max_value=len(EDGES) - 1)

    class Pilot(RuleBasedStateMachine):
        """Track the seven legal link positions independently of the CUE functions."""

        def __init__(self):
            super().__init__()
            self.missing = set()
            self.client = Memory()
            # Count actual machine starts and completed rule calls. Hypothesis
            # may start additional machines while exploring a sequence.
            coverage["examples"] += 1

        @initialize(links=st.sets(indices, min_size=1, max_size=len(EDGES)))
        def interrupted_start(self, links):
            # Do not depend on a random writer/execute/lose sequence occurring.
            # Hypothesis chooses the missing set. The remaining rules see the
            # durable prefix and must rediscover it on their next invocation.
            self.missing = set(links)
            self.client = Memory(EDGES[i] for i in sorted(links))
            self._execute(True)

        @rule(index=indices)
        def concurrent_writer(self, index):
            """A different writer toggles one link between invocations."""
            change(self.client.data, EDGES[index], add=index in self.missing)
            self.missing.symmetric_difference_update({index})
            coverage["writer"] += 1

        @rule(
            index=indices, mode=st.sampled_from(("revision", "blocker", "incomplete"))
        )
        def invalidate(self, index, mode):
            """Discovery succeeds, followed by drift on the precondition read."""
            missing = self.missing | {index}
            fake = Memory(EDGES[i] for i in missing)
            if mode == "revision":
                fake.interleave = lambda s: s.update(revision="changed")
            elif mode == "blocker":
                fake.interleave = lambda s: change(s, edge("blocks", 99, 14), add=True)
            else:
                fake.interleave = lambda s: s.update(complete=False)
            check(fake.run() == "hold" and not fake.calls, "stale candidate written")
            check(fake.records.count("read") >= 2, "precondition recheck missing")
            coverage["stale"] += 1

        @rule(
            index=indices,
            fault=st.sampled_from(("403", "429", "503", "page", "identity")),
        )
        def discovery_fault(self, index, fault):
            fake = Memory(EDGES[i] for i in self.missing | {index})
            if fault == "page":
                fake.data["complete"] = False
            elif fault == "identity":
                fake.data["identity"]["issues"][index % 5]["node"] += "-replaced"
            else:
                fake.read_error = OSError(fault)
            hold(fake, fault)
            coverage["conflict"] += 1

        @rule(lose=st.booleans())
        def execute(self, lose):
            self._execute(lose)

        def _execute(self, lose):
            prior = len(self.client.calls)
            repaired = sorted(self.missing)
            self.client.lose_reply = lose
            start = len(self.client.records)
            result = self.client.run()
            check(
                self.client.records[start] == "read",
                "did not rediscover after interruption",
            )
            if lose and repaired:
                check(result == "interrupted", "lost reply was not surfaced")
                repaired = repaired[:1]
                coverage["interrupted"] += 1
            else:
                check(result == "pass", "repair failed")
                coverage["reconciled"] += 1
            check(
                self.client.calls[prior:] == [EDGES[i] for i in repaired],
                "unexpected repair",
            )
            self.missing.difference_update(repaired)

        @invariant()
        def exact_state(self):
            expected = Memory(EDGES[i] for i in self.missing)
            check(
                normalized(self.client.data) == normalized(expected.data),
                "state differs",
            )
            source = deepcopy(self.client.data)
            decision = plan(
                source, evidence=evidence(), trusted=trusted(), grant=approval()
            )
            check(
                decision["verdict"] == ("repair" if self.missing else "pass"),
                "drift mismatch",
            )
            check(
                decision["changes"] == [EDGES[i] for i in sorted(self.missing)],
                "plan mismatch",
            )
            check(source == self.client.data, "planning modified its input")

    with TemporaryDirectory(prefix="pilot-hypothesis-") as home:
        set_hypothesis_home_dir(home)
        try:
            run_state_machine_as_test(
                Pilot,
                settings=settings(
                    max_examples=24,
                    stateful_step_count=12,
                    derandomize=True,
                    deadline=None,
                    database=None,
                ),
            )
        finally:
            set_hypothesis_home_dir(None)
    coverage["steps"] = sum(n for name, n in coverage.items() if name != "examples")
    for group in (
        "examples",
        "steps",
        "stale",
        "writer",
        "conflict",
        "reconciled",
        "interrupted",
    ):
        check(coverage[group] > 0, f"generated campaign omitted {group}")
    return dict(coverage)


if __name__ == "__main__":
    from regressions import deterministic

    print(
        json.dumps(
            {"deterministic": deterministic(), "generated": generated()}, sort_keys=True
        )
    )
