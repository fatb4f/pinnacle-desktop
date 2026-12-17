"""Bounded GitHub transport for the existing Host pilot.

Only GitHubExecutor can add a relationship. No create, edit, remove or
reparent operation exists here. Read pins and edge grants from CUE.
Do not treat an exception during apply as evidence that nothing was written.
"""

import hashlib
import json
import subprocess
from datetime import datetime
from functools import wraps
from pathlib import Path

from generated import Edge, Identity, Snapshot

REPO = "fatb4f/pinnacle-desktop"
ROOT = "repos/" + REPO
REPOSITORY_URL = "https://api.github.com/" + ROOT
ISSUES = REPOSITORY_URL + "/issues/"
NUMBERS = range(10, 15)
COUNTS = """query {
  repository(owner:"fatb4f", name:"pinnacle-desktop") {
    issues(first:1) { totalCount } pullRequests(first:1) { totalCount }
    labels(first:1) { totalCount } milestones(first:1) { totalCount }
  }
}"""
# Fail closed when the independent observer cannot see a complete connection.
# Limit work and response size. This pilot is intentionally repository-specific.
OBSERVE = (
    """
query {
  repository(owner:"fatb4f", name:"pinnacle-desktop") {
    labels(first:100) { ...Tags }
    milestones(first:100) {
      totalCount pageInfo { hasNextPage hasPreviousPage } nodes { id number title }
    }
    milestone(number:1) {
      id number title state updatedAt pullRequests(first:1) { totalCount }
      issues(first:10) { ...Edges }
    }
    issues(first:100) {
      totalCount pageInfo { hasNextPage hasPreviousPage }
      nodes { id number title body labels(first:100) { ...Tags } }
    }
    pullRequests(first:100) {
      totalCount pageInfo { hasNextPage hasPreviousPage }
      nodes { id number title body labels(first:100) { ...Tags } }
    }
    """
    + "\n".join(f"i{n}:issue(number:{n}) {{ ...Details }}" for n in NUMBERS)
    + """
  }
}
fragment Tags on LabelConnection {
  totalCount pageInfo { hasNextPage hasPreviousPage } nodes { id name }
}
fragment Reference on Issue { id fullDatabaseId number }
fragment Edges on IssueConnection {
  totalCount pageInfo { hasNextPage hasPreviousPage } nodes { ...Reference }
}
fragment Details on Issue {
  ...Reference title body state updatedAt labels(first:10) { ...Tags }
  milestone { id number } parent { ...Reference }
  subIssuesSummary { total }
  issueDependenciesSummary { totalBlocking totalBlockedBy }
  subIssues(first:10) { ...Edges }
  blocking(first:10) { ...Edges }
  blockedBy(first:10) { ...Edges }
}
"""
)


class GitHubError(RuntimeError):
    """Incomplete observation or uncertain execution. Rediscover before retry."""


def _require(ok):
    if not ok:
        raise GitHubError("inconsistent or incomplete GitHub observation")


def _count(value):
    # Do not let True, 1.0 or cancelling negative counts establish completeness.
    _require(type(value) is int and value >= 0)
    return value


def _number(value):
    _require(type(value) is int and value > 0)
    return value


def _object(pairs):
    obj = dict(pairs)
    _require(len(obj) == len(pairs))
    return obj


def _same(left, right):
    # Native identifiers and counts must agree in both type and value.
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False
    )


def _boundary(method):
    @wraps(method)
    def checked(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except (
            OSError,
            subprocess.SubprocessError,
            LookupError,
            ValueError,
            TypeError,
            AttributeError,
            UnicodeError,
        ) as exc:
            # Response bodies and gh diagnostics must not enter receipts.
            raise GitHubError(f"{method.__name__}: {type(exc).__name__}") from None

    return checked


def _catalog():
    pins, grants = json.loads(
        subprocess.check_output(
            ["cue", "export", ".", "-e", "[pins, edges]"],
            cwd=Path(__file__).resolve().parent,
            timeout=30,
            stderr=subprocess.PIPE,
        )
    )
    return Identity.model_validate(pins), [Edge.model_validate(e) for e in grants]


def _api(endpoint, method="GET", data=None):
    proc = subprocess.run(
        [
            "gh",
            "api",
            "--hostname",
            "github.com",
            "--method",
            method,
            endpoint,
            *(["--input", "-"] if data is not None else []),
        ],
        input=json.dumps(data) if data is not None else None,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if proc.returncode:
        raise GitHubError("gh request failed")
    return json.loads(proc.stdout, object_pairs_hook=_object)


def _graphql(query):
    response = _api("graphql", "POST", {"query": query})
    _require(response.get("errors", []) == [])
    return response["data"]["repository"]


def _unique(rows, key):
    _require(len(rows) == len({r[key] for r in rows}))


def _pages(path):
    rows = []
    sep = "&" if "?" in path else "?"
    for page in range(1, 21):
        part = _api(f"{ROOT}/{path}{sep}per_page=100&page={page}")
        _require(type(part) is list and len(part) <= 100)
        for row in part:
            _number(row["id"])
            _require(isinstance(row["node_id"], str) and row["node_id"])
        rows.extend(part)
        if len(part) < 100:
            _unique(rows, "id")
            _unique(rows, "node_id")
            return rows
    raise GitHubError("REST pagination budget exceeded")


def _nodes(connection, limit=100):
    rows = connection["nodes"]
    _require(
        connection["pageInfo"]["hasNextPage"] is False
        and connection["pageInfo"]["hasPreviousPage"] is False
        and type(rows) is list
        and len(rows) == _count(connection["totalCount"]) <= limit
        and all(isinstance(row["id"], str) and row["id"] for row in rows)
    )
    _unique(rows, "id")
    return rows


def _issue(row, label_ids, milestone, *, graphql=False):
    return {
        "number": row["number"],
        "title": row["title"],
        "state": row["state"].lower(),
        "body": hashlib.sha256(row["body"].encode()).hexdigest(),
        "id": int(row["fullDatabaseId"]) if graphql else row["id"],
        "node": row["id"] if graphql else row["node_id"],
        "labels": sorted(label_ids),
        "milestone": milestone,
        "pr": "pull_request" in row,
    }


def _snapshot(issues, labels, milestone, times, forward, reverse):
    def ordered(edges):
        _require(len(edges) == len(set(edges)))
        return [{"kind": k, "source": a, "target": b} for k, a, b in sorted(edges)]

    # Hash only valid, timezone-aware provider versions. A nonempty hash
    # of a missing or invalid updatedAt is not a usable precondition.
    _require(len(times) == 1 + len(NUMBERS))
    for value in times:
        _require(isinstance(value, str) and "T" in value and value.isascii())
        _require(datetime.fromisoformat(value).tzinfo is not None)
    return Snapshot.model_validate(
        {
            "complete": True,
            "errors": [],
            "revision": hashlib.sha256(json.dumps(times).encode()).hexdigest(),
            "identity": {
                "issues": issues,
                "milestones": [milestone],
                "labels": sorted(labels, key=lambda l: l["id"]),
            },
            "forward": ordered(forward),
            "reverse": ordered(reverse),
        }
    )


class GitHub:
    """REST inventory and separate GraphQL observer. Neither issues mutations."""

    @_boundary
    def __init__(self):
        identity, _ = _catalog()
        pins = identity.model_dump()
        self.issues = {r["number"]: r for r in pins["issues"]}
        self.labels = {r["node"]: r for r in pins["labels"]}
        (self.milestone,) = pins["milestones"]
        _require(sorted(self.issues) == list(NUMBERS) and len(self.labels) == 6)
        self.titles = {i["title"].casefold() for i in self.issues.values()}
        self.names = {l["name"].casefold() for l in self.labels.values()}

    def _candidate(self, row, tags):
        _number(row["number"])
        _require(type(tags) is list)
        # A missing body on an outsider can hide a second pilot marker.
        body = "" if row["body"] is None else row["body"].casefold()
        return (
            row["number"] in NUMBERS
            or row["title"].strip().casefold() in self.titles
            or "host-governance-pilot/v1/" in body
            or "planned contract: `.admin/contracts/pilot/" in body
            or any(l["name"].casefold() == "pilot:governance" for l in tags)
        )

    def _ref(self, row, *, graphql=False):
        """Join all three identifiers before reducing a reference to a number."""
        n = _number(row["number"])
        pin = self.issues[n]
        if graphql:
            _require(
                row["id"] == pin["node"]
                and str(row["fullDatabaseId"]) == str(pin["id"])
            )
        else:
            _require(
                row["node_id"] == pin["node"]
                and _number(row["id"]) == pin["id"]
                and row["url"] == ISSUES + str(n)
                and row.get("repository_url", REPOSITORY_URL) == REPOSITORY_URL
                and "pull_request" not in row
            )
        return n

    def _label(self, row, *, graphql=False):
        node = row["id"] if graphql else row["node_id"]
        pin = self.labels[node]
        # GitHub's GraphQL Label and Milestone lack numeric database IDs.
        _require(pin["name"] == row["name"])
        _require(graphql or pin["id"] == _number(row["id"]))
        return pin

    def _milestone(self, row, *, graphql=False):
        pin = self.milestone
        _require(
            _number(row["number"]) == pin["number"]
            and (
                row["id"] == pin["node"]
                if graphql
                else (_number(row["id"]), row["node_id"]) == (pin["id"], pin["node"])
            )
        )
        return pin["id"]

    @_boundary
    def read(self) -> Snapshot:
        counts = _graphql(COUNTS)
        rows = _pages("issues?state=all")
        labels = _pages("labels")
        milestones = _pages("milestones?state=all")
        prs = sum("pull_request" in row for row in rows)
        _require(prs == _count(counts["pullRequests"]["totalCount"]))
        _require(len(rows) - prs == _count(counts["issues"]["totalCount"]))
        _require(len(labels) == _count(counts["labels"]["totalCount"]))
        _require(len(milestones) == _count(counts["milestones"]["totalCount"]))
        _unique(rows, "number")
        _unique(milestones, "number")
        selected = [
            self._label(l) for l in labels if l["name"].casefold() in self.names
        ]
        _require(len(selected) == len(self.labels))
        candidates = {self._ref(r): r for r in rows if self._candidate(r, r["labels"])}
        _require(sorted(candidates) == list(NUMBERS))

        def reference(row):
            # Sparse references may omit fields. If an endpoint supplies
            # another version of an issue, it must agree with the inventory.
            number = self._ref(row)
            listed = candidates[number]
            for key in (
                "title",
                "body",
                "state",
                "updated_at",
                "labels",
                "milestone",
                "parent_issue_url",
                "sub_issues_summary",
                "issue_dependencies_summary",
            ):
                if key in row:
                    _require(_same(row[key], listed.get(key)))
            return number

        (m,) = [
            x
            for x in milestones
            if x["number"] == 1
            or x["title"].strip().casefold() == self.milestone["title"].casefold()
        ]
        members = sorted(
            self._ref(r)
            for r in rows
            if r["milestone"] is not None and _number(r["milestone"]["number"]) == 1
        )
        _require(len(members) == _count(m["open_issues"]) + _count(m["closed_issues"]))
        ms = {
            "id": self._milestone(m),
            "number": m["number"],
            "node": m["node_id"],
            "title": m["title"],
            "state": m["state"],
            "members": members,
        }
        times, issues, forward, reverse = [m["updated_at"]], [], [], []
        for n in NUMBERS:
            path = f"issues/{n}"
            r = _api(f"{ROOT}/{path}")
            _require(self._ref(r) == n)
            listed = candidates[n]
            for key in (
                "parent_issue_url",
                "sub_issues_summary",
                "issue_dependencies_summary",
            ):
                if key in listed:
                    _require(_same(listed[key], r.get(key)))
            _require(
                all(
                    _same(r[k], listed[k])
                    for k in (
                        "title",
                        "body",
                        "state",
                        "updated_at",
                        "labels",
                        "milestone",
                    )
                )
            )
            times.append(r["updated_at"])
            issues.append(
                _issue(
                    r,
                    [self._label(l)["id"] for l in r["labels"]],
                    self._milestone(r["milestone"])
                    if r["milestone"] is not None
                    else 0,
                )
            )
            if r.get("parent_issue_url") is not None:
                parent = reference(_api(f"{ROOT}/{path}/parent"))
                _require(r["parent_issue_url"] == ISSUES + str(parent))
                reverse.append(("parent", parent, n))
            children = _pages(path + "/sub_issues")
            _require(len(children) == _count(r["sub_issues_summary"]["total"]))
            forward.extend(("parent", n, reference(child)) for child in children)
            for name in ("blocking", "blocked_by"):
                edges = _pages(path + "/dependencies/" + name)
                total = r["issue_dependencies_summary"]["total_" + name]
                _require(len(edges) == _count(total))
                for other in edges:
                    if name == "blocking":
                        forward.append(("blocks", n, reference(other)))
                    else:
                        reverse.append(("blocks", reference(other), n))
        return _snapshot(issues, selected, ms, times, forward, reverse)

    @_boundary
    def independent(self) -> Snapshot:
        repo = _graphql(OBSERVE)
        labels = [
            self._label(l, graphql=True)
            for l in _nodes(repo["labels"])
            if l["name"].casefold() in self.names
        ]
        _require(len(labels) == len(self.labels))
        listed_issues = _nodes(repo["issues"])
        pulls = _nodes(repo["pullRequests"])
        for key in ("id", "number"):
            _unique(listed_issues + pulls, key)
        for row in pulls:
            _require(not self._candidate(row, _nodes(row["labels"])))
        candidates = {}
        for row in listed_issues:
            tags = _nodes(row["labels"])
            if self._candidate(row, tags):
                candidates[row["number"]] = row, tags
        _require(sorted(candidates) == list(NUMBERS))
        (listed,) = [
            x
            for x in _nodes(repo["milestones"])
            if x["number"] == 1
            or x["title"].strip().casefold() == self.milestone["title"].casefold()
        ]
        m = repo["milestone"]
        _require(
            all(_same(listed[k], m[k]) for k in ("id", "number", "title"))
            and _count(m["pullRequests"]["totalCount"]) == 0
        )
        ms = {
            "id": self._milestone(m, graphql=True),
            "number": m["number"],
            "node": m["id"],
            "title": m["title"],
            "state": m["state"].lower(),
            "members": sorted(
                self._ref(r, graphql=True) for r in _nodes(m["issues"], 10)
            ),
        }
        times, issues, forward, reverse = [m["updatedAt"]], [], [], []
        for n in NUMBERS:
            r = repo[f"i{n}"]
            _require(self._ref(r, graphql=True) == n)
            times.append(r["updatedAt"])
            row, listed_tags = candidates[n]
            _require(all(row[k] == r[k] for k in ("id", "title", "body")))
            detail_tags = _nodes(r["labels"], 10)
            _require(
                sorted(detail_tags, key=lambda l: l["id"])
                == sorted(listed_tags, key=lambda l: l["id"])
            )
            tags = [self._label(l, graphql=True)["id"] for l in detail_tags]
            mid = (
                self._milestone(r["milestone"], graphql=True)
                if r["milestone"] is not None
                else 0
            )
            issues.append(_issue(r, tags, mid, graphql=True))
            if r["parent"] is not None:
                reverse.append(("parent", self._ref(r["parent"], graphql=True), n))
            children = _nodes(r["subIssues"], 10)
            blocking = _nodes(r["blocking"], 10)
            blocked_by = _nodes(r["blockedBy"], 10)
            summary = r["issueDependenciesSummary"]
            _require(len(children) == _count(r["subIssuesSummary"]["total"]))
            _require(len(blocking) == _count(summary["totalBlocking"]))
            _require(len(blocked_by) == _count(summary["totalBlockedBy"]))
            for child in children:
                forward.append(("parent", n, self._ref(child, graphql=True)))
            for dependent in blocking:
                forward.append(("blocks", n, self._ref(dependent, graphql=True)))
            for blocker in blocked_by:
                reverse.append(("blocks", self._ref(blocker, graphql=True), n))
        return _snapshot(issues, labels, ms, times, forward, reverse)


class GitHubExecutor:
    """Apply one CUE-granted edge after the controller's fresh preflight."""

    @_boundary
    def __init__(self):
        identity, allowed = _catalog()
        self._ids = {r.number: r.id for r in identity.issues}
        self._allowed = frozenset((e.kind, e.source, e.target) for e in allowed)
        _require(
            sorted(self._ids) == list(NUMBERS)
            and len(set(self._ids.values())) == len(NUMBERS)
        )
        _require(len(allowed) == len(self._allowed) == 7)

    @_boundary
    def apply(self, edge: Edge) -> None:
        kind, source, target = edge.kind, edge.source, edge.target
        _require(
            type(source) is int
            and type(target) is int
            and (kind, source, target) in self._allowed
        )
        if kind == "parent":
            _api(
                f"{ROOT}/issues/{source}/sub_issues",
                "POST",
                {"sub_issue_id": self._ids[target]},
            )
        elif kind == "blocks":
            _api(
                f"{ROOT}/issues/{target}/dependencies/blocked_by",
                "POST",
                {"issue_id": self._ids[source]},
            )
        else:
            raise GitHubError("unknown relationship kind")
