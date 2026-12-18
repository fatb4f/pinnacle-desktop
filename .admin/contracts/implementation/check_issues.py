"""Read-only GitHub consistency check for the worker and conformance proposals."""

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
MILESTONES = {"codex": "MI_kwDOWWHq_c4BO4CF", "conformance": "MI_kwDOWWHq_c4BO_Rv"}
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
    67: "I_kwDOWWHq_c8AAAABp9v5BA",
    68: "I_kwDOWWHq_c8AAAABp9v7Tw",
    69: "I_kwDOWWHq_c8AAAABp9v9Qw",
    70: "I_kwDOWWHq_c8AAAABp9wAoA",
    71: "I_kwDOWWHq_c8AAAABp9wDsA",
    72: "I_kwDOWWHq_c8AAAABp9wHWg",
}
QUERY = """
query($umbrella: Int!, $milestone: Int!) {
  repository(owner: "fatb4f", name: "pinnacle-desktop") {
    id
    issue(number: $umbrella) {
      id number milestone { id }
      labels(first: 100) { totalCount nodes { name } }
      subIssues(first: 100) { totalCount nodes { id number } }
    }
    milestone(number: $milestone) {
      id title number
      issues(first: 100, states: [OPEN, CLOSED]) {
        totalCount
        nodes {
          id number title body
          labels(first: 100) { totalCount nodes { name } } parent { id number }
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


def labels(issue):
    connection = issue["labels"]
    names = {row["name"] for row in connection["nodes"]}
    require(len(names) == connection["totalCount"], "incomplete label read")
    return names


def verify(plan, repo, thread_digest=None, revision=None):
    topic = plan["topic"]
    root = plan["umbrella"]
    parent = plan["main"]["issue"]
    milestone = repo["milestone"]
    require(repo["id"] == REPO, "wrong repository")
    require(
        milestone["id"] == MILESTONES[topic]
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
    if topic == "conformance":
        require(
            {"kind:umbrella", "umbrella:architecture"} <= labels(umbrella),
            "wrong umbrella labels",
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
            issue["title"] == f"{unit['title']} · {topic}/{key}.cue",
            f"title drift #{n}",
        )
        body = issue["body"]
        require(
            re.findall(r"<!-- pinnacle:contract:([^ ]+) -->", body)
            == [f"{topic}:{key}"]
            and unit["source"] in body,
            f"wrong declaration #{n}",
        )
        if topic == "conformance":
            kind = "proposal" if key == "main" else "fragment"
            expected = {
                "origin:conversation",
                "umbrella:architecture",
                f"kind:{kind}",
                f"profile:{unit['ci']['profile']}",
            }
            require(expected <= labels(issue), f"label drift #{n}")
            require(
                unit["obligation"] in body and unit.get("reject", "") in body,
                f"scope drift #{n}",
            )
        if revision:
            prefix = f"https://github.com/fatb4f/pinnacle-desktop/blob/{revision}/"
            for path in (
                unit["source"],
                f".admin/contracts/implementation/{topic}/{key}.cue",
            ):
                require(prefix + path in body, f"source link drift #{n}")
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
    parser.add_argument("--topic", choices=MILESTONES, default="codex")
    parser.add_argument(
        "--revision", help="also require source links at this Git revision"
    )
    parser.add_argument("--current-thread", action="store_true")
    args = parser.parse_args()
    digest = None
    if args.current_thread:
        digest = hashlib.sha256(os.environ["CODEX_THREAD_ID"].encode()).hexdigest()
    subprocess.run(["cue", "vet", "-c", "./" + args.topic], cwd=HERE, check=True)
    plan = json.loads(
        subprocess.check_output(
            ["cue", "export", "./" + args.topic, "-e", "proposal"], cwd=HERE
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
    verify(plan, response["data"]["repository"], digest, args.revision)
