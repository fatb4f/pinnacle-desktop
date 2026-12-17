"""Offline provider tests. Every GitHub call terminates at a mock boundary."""

import subprocess
import unittest
from copy import deepcopy
from unittest.mock import patch

import github_io as gh
from generated import Edge


def connection(rows):
    return {
        "totalCount": len(rows),
        "pageInfo": {"hasNextPage": False, "hasPreviousPage": False},
        "nodes": rows,
    }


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
        "updated_at": "2026-12-17T01:02:03Z",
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
            "updated_at": "2026-12-17T01:02:03Z",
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
            "updatedAt": "2026-12-17T01:02:03Z",
            "body": "test",
            "labels": connection([labels[k] for k in r.labels]),
            "milestone": milestone if r.milestone else None,
        }
    graph["issues"] = connection(list(nodes.values()))
    graph["milestone"] = dict(
        milestone,
        updatedAt="2026-12-17T01:02:03Z",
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
            labels=deepcopy(nodes[n]["labels"]),
            parent=nodes.get(parent),
            subIssuesSummary={"total": len(children)},
            issueDependenciesSummary={
                "totalBlocking": len(deps),
                "totalBlockedBy": len(needs),
            },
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
        self.raw_api = gh._api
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
        page = [{"id": i, "node_id": f"x{i}"} for i in range(1, 101)]
        self.api.side_effect = [page, [page[0]]]
        with self.assertRaises(gh.GitHubError):
            gh._pages("labels")
        self.api.side_effect = [page, [{"id": 101, "node_id": "x101"}]]
        self.assertEqual(len(gh._pages("labels")), 101)

    def test_unrelated_issue_in_both_inventories(self):
        prior = self.observer.read()
        other = {"number": 99, "title": "Unrelated", "body": "", "milestone": None}
        self.rest["issues?state=all"].append(
            dict(other, id=99, node_id="other", labels=[])
        )
        rows = self.graph["issues"]["nodes"]
        self.graph["issues"] = connection(
            [*rows, dict(other, id="other", labels=connection([]))]
        )
        self.assertEqual(self.observer.read(), prior)
        self.assertEqual(self.observer.independent(), prior)

    def test_graphql_listing_must_match_alias(self):
        for key, value in (
            ("title", "Previous title"),
            ("body", "Changed body"),
            ("labels", connection([])),
        ):
            with self.subTest(key=key):
                _, self.graph = responses(self.pins, self.edges)
                self.graph["issues"]["nodes"][2][key] = value
                with self.assertRaises(gh.GitHubError):
                    self.observer.independent()
        _, self.graph = responses(self.pins, self.edges)
        self.graph["i12"]["labels"]["nodes"].reverse()
        self.assertEqual(self.observer.independent(), self.observer.read())

    def test_pilot_identity_in_pr_collection(self):
        rows = self.graph["issues"]["nodes"]
        self.graph["issues"] = connection(rows[:-1])
        self.graph["pullRequests"] = connection(rows[-1:])
        with self.assertRaises(gh.GitHubError):
            self.observer.independent()
        # The combined issue + PR count still matches the REST list.
        with self.assertRaises(gh.GitHubError):
            self.observer.read()

    def test_ambiguous_list_and_direct_references(self):
        rows = self.rest["issues?state=all"]
        rows[0] = dict(rows[0], parent_issue_url=gh.ISSUES + "12")
        with self.assertRaises(gh.GitHubError):
            self.observer.read()
        self.graph["milestones"]["nodes"][0]["number"] = True
        with self.assertRaises(gh.GitHubError):
            self.observer.independent()

    def test_inconsistent_graphql_counts_and_pagination(self):
        for defect in (
            {"blockedBy": connection([])},
            {"subIssuesSummary": {"total": 1}},
            {"blockedBy": dict(self.graph["i13"]["blockedBy"], totalCount=True)},
            {
                "blockedBy": dict(
                    self.graph["i13"]["blockedBy"],
                    pageInfo={"hasNextPage": False, "hasPreviousPage": True},
                )
            },
        ):
            with self.subTest(defect=defect):
                _, self.graph = responses(self.pins, self.edges)
                self.graph["i13"].update(defect)
                with self.assertRaises(gh.GitHubError):
                    self.observer.independent()

    def test_rest_counts_and_numeric_ids_are_strict(self):
        def invalid_counts(rest):
            rest["milestones?state=all"][0].update(open_issues=5, closed_issues=-1)

        def boolean_count(rest):
            rest["issues/13"]["issue_dependencies_summary"]["total_blocked_by"] = True

        def floating_label(rest):
            label = rest["labels"][0]
            label["id"] = float(label["id"])

        def floating_dependency(rest):
            links = rest["issues/13/dependencies/blocked_by"]
            links[0] = dict(links[0], id=float(links[0]["id"]))

        def boolean_milestone(rest):
            rest["issues/12"]["milestone"] = dict(
                rest["issues/12"]["milestone"], number=True
            )

        for defect in (
            invalid_counts,
            boolean_count,
            floating_label,
            floating_dependency,
            boolean_milestone,
        ):
            with self.subTest(defect=defect.__name__):
                self.rest, _ = responses(self.pins, self.edges)
                defect(self.rest)
                with self.assertRaises(gh.GitHubError):
                    self.observer.read()

    def test_duplicate_json_key_or_http_error(self):
        for code, raw in ((0, '{"summary":{"total":2,"total":0}}'), (1, "[]")):
            proc = subprocess.CompletedProcess([], code, stdout=raw)
            with patch.object(subprocess, "run", return_value=proc) as run:
                with self.assertRaises(gh.GitHubError):
                    self.raw_api("graphql")
                run.assert_called_once()

    def test_disagreeing_relationship_records(self):
        for route, key, wrong in (
            ("issues/11/sub_issues", "state", "closed"),
            ("issues/13/dependencies/blocked_by", "title", "renamed"),
            ("issues/12/dependencies/blocking", "body", "moved"),
            (
                "issues/11/sub_issues",
                "repository_url",
                "https://api.github.com/repos/other/project",
            ),
            ("issues/12/parent", "updated_at", "2026-12-17T02:03:04Z"),
        ):
            with self.subTest(route=route, key=key):
                self.rest, _ = responses(self.pins, self.edges)
                if route.endswith("/parent"):
                    self.rest[route] = self.rest[route] | {key: wrong}
                else:
                    rows = self.rest[route]
                    rows[0] = rows[0] | {key: wrong}
                with self.assertRaises(gh.GitHubError):
                    self.observer.read()

    def test_malformed_versions_do_not_produce_a_revision(self):
        for stamp in (
            " ",
            "\u200b",
            "unknown",
            None,
            "2026-12-17T00:00:00",
            "2026-13-32T05:00:00Z",
        ):
            with self.subTest(stamp=stamp):
                self.graph["i12"]["updatedAt"] = stamp
                self.rest["issues/12"]["updated_at"] = stamp
                with self.assertRaises(gh.GitHubError):
                    self.observer.independent()
                with self.assertRaises(gh.GitHubError):
                    self.observer.read()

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
