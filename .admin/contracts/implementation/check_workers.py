"""Read-only GitHub consistency check for the Codex worker proposal."""

import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Stable public GitHub identities confirmed independently of issue numbers.
REPO = "R_kgDOWWHq_Q"
MILESTONE = "MI_kwDOWWHq_c4BO4CF"
IDS = {
    1: "I_kwDOWWHq_c8AAAABpMDoGg",
    58: "I_kwDOWWHq_c8AAAABprrJzA",
    59: "I_kwDOWWHq_c8AAAABprrTPw",
    60: "I_kwDOWWHq_c8AAAABprrX9Q",
    61: "I_kwDOWWHq_c8AAAABprrc7w",
    62: "I_kwDOWWHq_c8AAAABprrifg",
    63: "I_kwDOWWHq_c8AAAABprrnUw",
    64: "I_kwDOWWHq_c8AAAABprrr5g",
    65: "I_kwDOWWHq_c8AAAABprrwnw",
    66: "I_kwDOWWHq_c8AAAABprr1QA",
}
QUERY = """
query($umbrella: Int!, $milestone: Int!) {
  repository(owner: "fatb4f", name: "pinnacle-desktop") {
    id
    issue(number: $umbrella) {
      id number milestone { id }
      subIssues(first: 100) { totalCount nodes { id number } }
    }
    milestone(number: $milestone) {
      id title number
      issues(first: 100, states: [OPEN, CLOSED]) {
        totalCount
        nodes {
          id number title body parent { id number }
          subIssues(first: 100) { totalCount nodes { id number } }
          blockedBy(first: 100) { totalCount nodes { id number } }
          blocking(first: 100) { totalCount nodes { id number } }
        }
      }
    }
  }
}
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identities(connection):
    items = connection["nodes"]
    result = {row["number"]: row["id"] for row in items}
    require(
        len(result) == len(items) == connection["totalCount"],
        "partial or duplicate page",
    )
    return result


def verify(plan, repo, thread_digest=None):
    root = plan["umbrella"]
    parent = plan["main"]["issue"]
    milestone = repo["milestone"]
    require(repo["id"] == REPO, "wrong repository")
    require(
        milestone["id"] == MILESTONE
        and all(milestone[k] == v for k, v in plan["milestone"].items()),
        "milestone mismatch",
    )
    umbrella = repo["issue"]
    require(
        umbrella["id"] == IDS[root]
        and umbrella["number"] == root
        and umbrella["milestone"] is None,
        "invalid umbrella",
    )
    require(
        identities(umbrella["subIssues"]).get(parent) == IDS[parent], "missing proposal"
    )
    members = milestone["issues"]
    units = {"main": plan["main"], **plan["fragments"]}
    native = {v["issue"]: IDS[v["issue"]] for v in units.values()}
    require(identities(members) == native, "unexpected milestone membership")
    by_number = {row["number"]: row for row in members["nodes"]}
    needs = {
        v["issue"]: {units[k]["issue"] for k in v.get("needs", [])}
        for v in units.values()
    }
    markers = set()
    for key, unit in units.items():
        n = unit["issue"]
        issue = by_number[n]
        ancestor = root if key == "main" else parent
        require(
            issue["parent"] == {"number": ancestor, "id": IDS[ancestor]},
            f"wrong parent #{n}",
        )
        require(
            issue["title"] == f"{unit['title']} · codex/{key}.cue", f"title drift #{n}"
        )
        body = issue["body"]
        require(
            re.findall(r"<!-- pinnacle:contract:([^ ]+) -->", body) == [f"codex:{key}"]
            and unit["source"] in body,
            f"wrong declaration #{n}",
        )
        found = re.findall(r"<!-- codex-thread-id-sha256: ([a-f0-9]{64}) -->", body)
        require(len(found) == 1, f"invalid thread marker #{n}")
        markers.update(found)
        edges = {
            "subIssues": set(native) - {parent} if n == parent else set(),
            "blockedBy": needs[n],
            "blocking": {other for other, deps in needs.items() if n in deps},
        }
        for field, expected in edges.items():
            require(
                identities(issue[field]) == {i: IDS[i] for i in expected},
                f"{field} drift #{n}",
            )
    require(len(markers) == 1, "inconsistent conversation markers")
    if thread_digest is not None:
        require(markers == {thread_digest}, "wrong originating thread")
    print(
        f"Verified {len(units)} issues, both directions of each hierarchy link and "
        f"{sum(map(len, needs.values()))} dependencies. No writes."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current-thread", action="store_true")
    args = parser.parse_args()
    digest = None
    if args.current_thread:
        digest = hashlib.sha256(os.environ["CODEX_THREAD_ID"].encode()).hexdigest()
    plan = json.loads(
        subprocess.check_output(
            ["cue", "export", "./codex", "-e", "proposal"], cwd=HERE
        )
    )
    response = json.loads(
        subprocess.check_output(
            [
                "gh",
                "api",
                "graphql",
                "-f",
                "query=" + QUERY,
                "-F",
                f"umbrella={plan['umbrella']}",
                "-F",
                f"milestone={plan['milestone']['number']}",
            ],
            timeout=45,
        )
    )
    require(not response.get("errors"), "incomplete GitHub read")
    verify(plan, response["data"]["repository"], digest)
