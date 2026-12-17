"""Offline provider tests. Every GitHub call terminates at a mock boundary."""

import subprocess
import unittest
from copy import deepcopy
from unittest.mock import patch

import github_io as gh
from generated import Edge


def connection(rows):
    return {"totalCount": len(rows), "pageInfo": {"hasNextPage": False}, "nodes": rows}


def responses(pins, edges):
    """Render one synthetic copy in each wire format. Do not fetch issue bodies."""
    (m,) = pins.milestones
    tags = {l.id: {"id": l.id, "node_id": l.node, "name": l.name} for l in pins.labels}
    ms = {
        "id": m.id,
        "node_id": m.node,
        "number": m.number,
        "title": m.title,
        "state": m.state,
        "updated_at": "t",
        "open_issues": 4,
        "closed_issues": 0,
    }
    labels = {l.id: {"id": l.node, "name": l.name} for l in pins.labels}
    milestone = {"id": m.node, "number": m.number, "title": m.title}
    graph = {
        "labels": connection(list(labels.values())),
        "milestones": connection([milestone]),
        "pullRequests": connection([]),
    }
    rest, rows, nodes = {}, {}, {}
    for r in pins.issues:
        n = r.number
        rows[n] = {
            "id": r.id,
            "number": n,
            "node_id": r.node,
            "title": r.title,
            "state": "open",
            "url": gh.ISSUES + str(n),
            "updated_at": "t",
            "body": "test",
            "labels": [tags[k] for k in r.labels],
            "milestone": ms if r.milestone else None,
        }
        nodes[n] = {
            "id": r.node,
            "number": n,
            "fullDatabaseId": str(r.id),
            "title": r.title,
            "state": "OPEN",
            "updatedAt": "t",
            "body": "test",
            "labels": connection([labels[k] for k in r.labels]),
            "milestone": milestone if r.milestone else None,
        }
    graph["issues"] = connection(list(nodes.values()))
    graph["milestone"] = dict(
        milestone,
        updatedAt="t",
        state="OPEN",
        pullRequests={"totalCount": 0},
        issues=connection([nodes[n] for n in m.members]),
    )
    rest["labels"] = list(tags.values())
    rest["milestones?state=all"] = [ms]
    rest["issues?state=all"] = list(reversed(rows.values()))
    for n, row in rows.items():
        path = f"issues/{n}"
        parent = next(
            (e.source for e in edges if e.kind == "parent" and e.target == n), None
        )
        children = [e.target for e in edges if e.kind == "parent" and e.source == n]
        deps = [e.target for e in edges if e.kind == "blocks" and e.source == n]
        needs = [e.source for e in edges if e.kind == "blocks" and e.target == n]
        row.update(
            sub_issues_summary={"total": len(children)},
            issue_dependencies_summary={
                "total_blocking": len(deps),
                "total_blocked_by": len(needs),
            },
        )
        if parent:
            row["parent_issue_url"] = rows[parent]["url"]
            rest[path + "/parent"] = rows[parent]
        rest[path] = row
        rest[path + "/sub_issues"] = [rows[k] for k in children]
        rest[path + "/dependencies/blocking"] = [rows[k] for k in deps]
        rest[path + "/dependencies/blocked_by"] = [rows[k] for k in needs]
        graph[f"i{n}"] = dict(
            nodes[n],
            parent=nodes.get(parent),
            subIssues=connection([nodes[k] for k in children]),
            blockedBy=connection([nodes[k] for k in needs]),
            blocking=connection([nodes[k] for k in deps]),
        )
    return rest, graph


class Transport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pins, cls.edges = gh._catalog()
        cls.observer = gh.GitHub()
        cls.executor = gh.GitHubExecutor()

    def setUp(self):
        self.rest, self.graph = responses(self.pins, self.edges)
        self.api = self.enterContext(patch.object(gh, "_api", side_effect=self.reply))

    def reply(self, path, method="GET", data=None):
        if path == "graphql":
            self.assertEqual(method, "POST")
            self.assertIn(data["query"], [gh.OBSERVE, gh.COUNTS])
            return {"data": {"repository": self.graph}}
        self.assertEqual(method, "GET")
        self.assertTrue(path.startswith(gh.ROOT + "/"))
        key = path.removeprefix(gh.ROOT + "/").split("per_page=")[0].rstrip("?&")
        return self.rest[key]

    def test_bidirectional_all_seven(self):
        state = self.observer.read()
        self.assertEqual(state, self.observer.independent())
        self.assertEqual(state.forward, state.reverse)
        self.assertCountEqual(state.forward, self.edges)
        self.assertEqual([x.number for x in state.identity.issues], list(range(10, 15)))
        self.assertEqual(state.identity.milestones, self.pins.milestones)

    def test_count_mismatch_and_duplicate_pages(self):
        self.rest["issues?state=all"].pop()
        with self.assertRaises(gh.GitHubError):
            self.observer.read()
        page = [{"id": i, "node_id": f"x{i}"} for i in range(100)]
        self.api.side_effect = [page, [page[0]]]
        with self.assertRaises(gh.GitHubError):
            gh._pages("labels")
        self.api.side_effect = [page, [{"id": 100, "node_id": "x100"}]]
        self.assertEqual(len(gh._pages("labels")), 101)

    def test_incomplete_or_inconsistent_edges(self):
        self.rest["issues/11/sub_issues"].pop()
        with self.assertRaises(gh.GitHubError):
            self.observer.read()
        self.graph["i11"]["subIssues"]["pageInfo"]["hasNextPage"] = True
        with self.assertRaises(gh.GitHubError):
            self.observer.independent()
        self.api.side_effect = [
            {"data": {"repository": self.graph}, "errors": [{"code": 403}]}
        ]
        with self.assertRaises(gh.GitHubError):
            self.observer.independent()

    def test_identity_substitution(self):
        for key, wrong in (
            ("number", 14),
            ("id", "replacement"),
            ("fullDatabaseId", "1"),
        ):
            with self.subTest(key=key):
                _, self.graph = responses(self.pins, self.edges)
                links = self.graph["i13"]["blockedBy"]["nodes"]
                links[0] = dict(links[0], **{key: wrong})
                with self.assertRaises(gh.GitHubError):
                    self.observer.independent()
        child = deepcopy(self.rest["issues/11/sub_issues"][0])
        child["number"] = 14
        self.rest["issues/11/sub_issues"][0] = child
        with self.assertRaises(gh.GitHubError):
            self.observer.read()

    def test_fixed_routes_and_no_retry(self):
        self.api.side_effect = None
        ids = {i.number: i.id for i in self.pins.issues}
        for edge in self.edges:
            self.api.reset_mock()
            self.executor.apply(edge)
            if edge.kind == "blocks":
                path = f"issues/{edge.target}/dependencies/blocked_by"
                body = {"issue_id": ids[edge.source]}
            else:
                path = f"issues/{edge.source}/sub_issues"
                body = {"sub_issue_id": ids[edge.target]}
            self.api.assert_called_once_with(gh.ROOT + "/" + path, "POST", body)
        self.api.reset_mock()
        with self.assertRaises(gh.GitHubError):
            self.executor.apply(Edge(kind="blocks", source=14, target=10))
        self.api.assert_not_called()
        self.api.side_effect = subprocess.TimeoutExpired("gh", 30)
        with self.assertRaises(gh.GitHubError):
            self.executor.apply(self.edges[0])
        self.api.assert_called_once()

    def test_redact_errors(self):
        self.api.side_effect = ValueError("private response")
        with self.assertRaises(gh.GitHubError) as failure:
            self.observer.read()
        self.assertNotIn("private response", str(failure.exception))


if __name__ == "__main__":
    unittest.main()
