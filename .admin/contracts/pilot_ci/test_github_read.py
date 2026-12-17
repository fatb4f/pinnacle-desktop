"""Independent fake-provider expectations for the privileged read boundary.

No test performs a network request. Fixture values here are synthetic controls;
their expected identities, edges and verdicts do not come from candidate code.
"""

from __future__ import annotations

import copy
import hashlib
import io
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import urllib.parse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import github_read as gh


BASE = "a" * 40
HEAD = "b" * 40
TREE = "c" * 40
BASE_TREE = "d" * 40
NOW = 1_800_000_000_000_000_000
PREFIX = "/repos/fatb4f/pinnacle-desktop"
BASE_REF = "integration/pilot-reconciliation"
SCHEMA_REF = "fragment/pilot-reconciliation/schema"
RELATIONS = [
    {"kind": "parent", "source": 10, "target": 11},
    {"kind": "parent", "source": 11, "target": 12},
    {"kind": "parent", "source": 11, "target": 13},
    {"kind": "parent", "source": 11, "target": 14},
    {"kind": "blocks", "source": 12, "target": 13},
    {"kind": "blocks", "source": 12, "target": 14},
    {"kind": "blocks", "source": 13, "target": 14},
]


def control() -> tuple[dict, dict, dict]:
    profiles = {
        str(number): {
            "repository": gh.REPOSITORY, "pr": number, "issue": number - 3,
            "name": name, "enabled": number == 15, "approvedBase": BASE,
            "baseRef": BASE_REF, "headRef": f"fragment/pilot-reconciliation/{name}",
            "checks": [],
        }
        for number, name in ((15, "schema"), (16, "adapter"), (17, "verification"))
    }
    labels = [{"id": 901, "node_id": "label_901", "name": "pilot:governance"}]
    milestone = {"id": 701, "node_id": "milestone_701", "number": 1,
                 "title": "Pilot:Governance", "state": "open", "members": [11, 12, 13, 14]}
    issues = []
    records = {}
    for number in range(10, 15):
        body = f"Synthetic fixture issue {number}."
        pin = {"number": number, "id": 1000 + number, "node_id": f"issue_{number}",
               "title": f"Pilot:{number}", "body_sha256": hashlib.sha256(body.encode()).hexdigest(),
               "labels": [901], "milestone": 0 if number == 10 else 701,
               "state": "open", "pr": False}
        issues.append(pin)
        parent = {11: 10, 12: 11, 13: 11, 14: 11}.get(number)
        records[number] = {
            "number": number, "id": pin["id"], "node_id": pin["node_id"],
            "title": pin["title"], "body": body, "labels": copy.deepcopy(labels), "state": "open",
            "milestone": None if number == 10 else {"id": 701, "number": 1},
            "parent_issue_url": f"{gh.API_ROOT}{PREFIX}/issues/{parent}" if parent else None,
            "sub_issues_summary": {"total": {10: 1, 11: 3}.get(number, 0)},
            "issue_dependencies_summary": {"total_blocked_by": {13: 1, 14: 2}.get(number, 0),
                                           "total_blocking": {12: 2, 13: 1}.get(number, 0)},
        }
    fixture = {"issues": issues, "labels": labels, "milestone": milestone, "relations": RELATIONS}
    data: dict[str, object] = {}
    for number, issue in records.items():
        data[f"{PREFIX}/issues/{number}"] = issue
        data[f"{PREFIX}/issues/{number}/sub_issues"] = [records[target] for target in {10: [11], 11: [12, 13, 14]}.get(number, [])]
        data[f"{PREFIX}/issues/{number}/dependencies/blocked_by"] = [records[source] for source in {13: [12], 14: [12, 13]}.get(number, [])]
        data[f"{PREFIX}/issues/{number}/dependencies/blocking"] = [records[target] for target in {12: [13, 14], 13: [14]}.get(number, [])]
    prs = []
    for number in (15, 16, 17):
        profile = profiles[str(number)]
        pr = {"id": 2000 + number, "number": number, "state": "open", "draft": True, "merged": False,
              "user": {"login": "author", "type": "User"},
              "head": {"sha": HEAD, "ref": profile["headRef"], "repo": {"full_name": gh.REPOSITORY}},
              "base": {"sha": BASE, "ref": BASE_REF, "repo": {"full_name": gh.REPOSITORY}}}
        prs.append(pr)
        data[f"{PREFIX}/pulls/{number}"] = pr
        data[f"{PREFIX}/pulls/{number}/reviews"] = []
        data[f"{PREFIX}/pulls/{number}/comments"] = []
        data[f"{PREFIX}/issues/{number}/comments"] = []
    data[f"{PREFIX}/pulls?state=all"] = prs
    data[f"{PREFIX}/commits/{HEAD}"] = {"sha": HEAD, "commit": {"tree": {"sha": TREE}}}
    data[f"{PREFIX}/commits/{BASE}"] = {"sha": BASE, "commit": {"tree": {"sha": BASE_TREE}}}
    data[f"{PREFIX}/branches/{urllib.parse.quote(SCHEMA_REF, safe='')}"] = {"name": SCHEMA_REF, "commit": {"sha": HEAD}}
    data[f"{PREFIX}/branches/{urllib.parse.quote(BASE_REF, safe='')}"] = {"name": BASE_REF, "commit": {"sha": BASE}}
    data[f"{PREFIX}/milestones/1"] = {**{k: v for k, v in milestone.items() if k != "members"}, "open_issues": 4, "closed_issues": 0}
    data[f"{PREFIX}/issues?milestone=1&state=all"] = [records[n] for n in (11, 12, 13, 14)]
    data[f"{PREFIX}/labels"] = labels
    data[f"{PREFIX}/issues/9"] = {"id": 1009, "number": 9, "state": "open", "body": "Advisory; independent approval remains required."}
    data[f"{PREFIX}/actions/workflows"] = {"total_count": 1, "workflows": [{"id": 301, "name": "Repository layout", "path": ".github/workflows/tree.yml", "state": "active"}]}
    return profiles, fixture, data


class FakeAPI:
    def __init__(self, data: dict) -> None:
        self.data = copy.deepcopy(data)
        self.calls: list[str] = []
        self.fail: set[str] = set()
        self.override = None

    def __call__(self, path: str):
        self.calls.append(path)
        if path in self.fail:
            raise OSError("fixture transport failed")
        if self.override is not None:
            changed = self.override(path)
            if changed is not None:
                return changed
        parsed = urllib.parse.urlsplit(path)
        query = urllib.parse.parse_qs(parsed.query)
        page = int(query.pop("page", ["1"])[0])
        per_page = int(query.pop("per_page", ["100"])[0])
        suffix = urllib.parse.urlencode({k: v[0] for k, v in query.items()})
        key = parsed.path + ("?" + suffix if suffix else "")
        value = copy.deepcopy(self.data[key])
        lower = (page - 1) * per_page
        if isinstance(value, list):
            return value[lower:lower + per_page]
        if isinstance(value, dict) and "total_count" in value:
            for name in ("workflows", "jobs", "artifacts"):
                if name in value:
                    value[name] = value[name][lower:lower + per_page]
        return value


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.profiles, self.fixture, data = control()
        self.api = FakeAPI(data)
        self.policy = patch.object(gh, "_load_policy", return_value=(self.profiles, self.fixture))
        self.policy.start()
        self.addCleanup(self.policy.stop)

    def read(self, **overrides):
        args = {"expected_base": BASE, "expected_head": HEAD, "clock_ns": lambda: NOW}
        args.update(overrides)
        return gh.read_snapshot(gh.REPOSITORY, 15, self.api, **args)

    def assertHeld(self, result, reason):
        self.assertFalse(result["complete"], result)
        self.assertTrue(any(reason in item for item in result["gaps"]), result)

    def review(self, **overrides):
        value = {"id": 401, "state": "APPROVED", "commit_id": HEAD,
                 "submitted_at": "2026-12-17T00:00:00Z", "author_association": "COLLABORATOR",
                 "user": {"login": "reviewer", "type": "User"}}
        value.update(overrides)
        return value

    def test_complete_fixed_profile_has_measured_tree_and_separate_no_approval(self):
        result = self.read()
        self.assertTrue(result["complete"], result)
        self.assertTrue(result["fixtureIntact"])
        self.assertEqual(result["tree"], TREE)
        self.assertEqual(result["baseTree"], BASE_TREE)
        self.assertEqual(result["head"], HEAD)
        self.assertEqual(result["base"], BASE)
        self.assertEqual(result["observedNs"], NOW)
        self.assertEqual(result["approvals"], [])
        self.assertEqual(result["drafts"], {"15": True, "16": True, "17": True})

    def test_independent_current_human_review_is_reported(self):
        self.api.data[f"{PREFIX}/pulls/15/reviews"] = [self.review()]
        result = self.read()
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["approvals"], [{"login": "reviewer", "reviewId": 401, "head": HEAD,
                                             "submittedAt": "2026-12-17T00:00:00Z", "authorAssociation": "COLLABORATOR"}])

    def test_stale_self_bot_and_unaffiliated_reviews_do_not_approve(self):
        cases = [self.review(commit_id="e" * 40), self.review(user={"login": "author", "type": "User"}),
                 self.review(user={"login": "bot", "type": "Bot"}), self.review(author_association="NONE")]
        for review in cases:
            with self.subTest(review=review):
                self.api.data[f"{PREFIX}/pulls/15/reviews"] = [review]
                result = self.read()
                self.assertTrue(result["complete"], result)
                self.assertEqual(result["approvals"], [])

    def test_latest_dismissal_or_changes_request_withdraws_approval(self):
        for state in ("DISMISSED", "CHANGES_REQUESTED"):
            with self.subTest(state=state):
                self.api.data[f"{PREFIX}/pulls/15/reviews"] = [self.review(), self.review(id=402, state=state, submitted_at="2026-12-17T01:00:00Z")]
                self.assertEqual(self.read()["approvals"], [])

    def test_comment_does_not_create_or_withdraw_an_approval(self):
        self.api.data[f"{PREFIX}/pulls/15/reviews"] = [self.review(state="COMMENTED")]
        self.assertEqual(self.read()["approvals"], [])
        self.api.data[f"{PREFIX}/pulls/15/reviews"] = [self.review(), self.review(id=402, state="COMMENTED", submitted_at="2026-12-17T01:00:00Z")]
        self.assertEqual(len(self.read()["approvals"]), 1)

    def test_future_or_invalid_review_timestamp_holds_discovery(self):
        for value in ("2099-01-01T00:00:00Z", "yesterday", None):
            with self.subTest(value=value):
                self.api.data[f"{PREFIX}/pulls/15/reviews"] = [self.review(submitted_at=value)]
                self.assertHeld(self.read(), "review-malformed")

    def test_missing_required_expected_pins_hold(self):
        self.assertHeld(self.read(expected_head=None), "expected-pins-missing")

    def test_different_caller_base_cannot_select_weaker_profile(self):
        self.assertHeld(self.read(expected_base="e" * 40), "base-outside-profile")

    def test_live_base_change_holds(self):
        self.api.data[f"{PREFIX}/pulls/15"]["base"]["sha"] = "e" * 40
        self.assertHeld(self.read(), "base-mismatch")

    def test_synthetic_merge_cannot_replace_head(self):
        self.assertHeld(self.read(expected_head="f" * 40), "head-mismatch")

    def test_changed_head_between_bracket_reads_holds(self):
        key = f"{PREFIX}/pulls/15"
        def change(path):
            if path == key and self.api.calls.count(key) == 2:
                value = copy.deepcopy(self.api.data[key])
                value["head"]["sha"] = "e" * 40
                return value
            return None
        self.api.override = change
        self.assertHeld(self.read(), "candidate-changed-during-discovery")

    def test_changed_branch_at_final_read_holds(self):
        key = f"{PREFIX}/branches/{urllib.parse.quote(SCHEMA_REF, safe='')}"
        def change(path):
            if path == key and self.api.calls.count(key) == 2:
                return {"name": SCHEMA_REF, "commit": {"sha": "e" * 40}}
            return None
        self.api.override = change
        self.assertHeld(self.read(), "head-branch-changed")

    def test_revoked_review_during_discovery_cannot_qualify(self):
        key = f"{PREFIX}/pulls/15/reviews"
        path = key + "?per_page=100&page=1"
        self.api.data[key] = [self.review()]
        def revoke(request):
            if request == path and self.api.calls.count(path) == 2:
                return [self.review(state="DISMISSED")]
            return None
        self.api.override = revoke
        result = self.read()
        self.assertHeld(result, "reviews-changed-during-discovery")
        self.assertEqual(result["approvals"], [])

    def test_wrong_native_body_or_id_holds_fixture(self):
        for field, value in (("body", "changed fixture"), ("id", 99999)):
            with self.subTest(field=field):
                _, _, data = control()
                self.api = FakeAPI(data)
                self.api.data[f"{PREFIX}/issues/12"][field] = value
                result = self.read()
                self.assertHeld(result, "fixture-identity:12")
                self.assertFalse(result["fixtureIntact"])

    def test_missing_reciprocal_relation_holds(self):
        self.api.data[f"{PREFIX}/issues/12/dependencies/blocking"] = []
        result = self.read()
        self.assertHeld(result, "fixture-relations")
        self.assertFalse(result["fixtureIntact"])

    def test_conflicting_relationship_record_holds(self):
        rows = self.api.data[f"{PREFIX}/issues/11/sub_issues"]
        rows[0]["body"] = "stale or conflicting native record"
        self.assertHeld(self.read(), "fixture-reference:11")

    def test_unexpected_milestone_member_holds(self):
        self.api.data[f"{PREFIX}/issues?milestone=1&state=all"].append(self.api.data[f"{PREFIX}/issues/10"])
        self.assertHeld(self.read(), "fixture-members")

    def test_missing_collection_endpoint_holds(self):
        del self.api.data[f"{PREFIX}/actions/workflows"]
        self.assertHeld(self.read(), "read-failed")

    def test_collection_total_mismatch_holds(self):
        self.api.data[f"{PREFIX}/actions/workflows"]["total_count"] = 2
        self.assertHeld(self.read(), "pagination-incomplete")

    def test_missing_second_page_holds_even_when_targets_were_on_first(self):
        all_prs = self.api.data[f"{PREFIX}/pulls?state=all"]
        all_prs.extend({"id": 9000 + n, "number": 9000 + n} for n in range(100))
        self.api.fail.add(f"{PREFIX}/pulls?state=all&per_page=100&page=2")
        self.assertHeld(self.read(), "read-failed")

    def test_duplicate_record_on_second_page_holds(self):
        all_prs = self.api.data[f"{PREFIX}/pulls?state=all"]
        all_prs.extend({"id": 9000 + n, "number": 9000 + n} for n in range(97))
        all_prs.append(copy.deepcopy(all_prs[0]))
        self.assertHeld(self.read(), "pagination-duplicate")

    def test_pagination_is_bounded(self):
        all_prs = self.api.data[f"{PREFIX}/pulls?state=all"]
        all_prs.extend({"id": 9000 + n, "number": 9000 + n} for n in range(2000))
        result = self.read()
        self.assertHeld(result, "pagination-limit")
        self.assertFalse(any("page=21" in call for call in self.api.calls))

    def test_changed_draft_state_holds(self):
        self.api.data[f"{PREFIX}/pulls/16"]["draft"] = False
        self.assertHeld(self.read(), "draft-state:16")

    def test_malformed_nested_records_hold_instead_of_crashing(self):
        self.api.data[f"{PREFIX}/pulls/15"]["head"] = "not an object"
        self.assertHeld(self.read(), "malformed-discovery")

    def test_failed_clock_holds(self):
        self.assertHeld(self.read(clock_ns=lambda: 0), "independent-clock-unavailable")

    def test_policy_missing_holds_without_api_calls(self):
        with patch.object(gh, "_load_policy", side_effect=FileNotFoundError):
            self.assertHeld(self.read(), "trusted-policy-unavailable")
        self.assertEqual(self.api.calls, [])

    def test_unknown_identity_never_queries_remote(self):
        result = gh.read_snapshot(gh.REPOSITORY, 99, self.api, expected_base=BASE, expected_head=HEAD)
        self.assertHeld(result, "profile-identity")
        self.assertEqual(self.api.calls, [])


def run_control() -> dict:
    run = {"id": 501, "run_attempt": 1, "head_sha": HEAD, "workflow_id": 301,
           "repository": {"full_name": gh.REPOSITORY}, "path": ".github/workflows/pilot-ci.yml",
           "event": "push", "head_branch": "ci/pilot-schema", "status": "in_progress", "conclusion": None,
           "html_url": "https://github.com/fatb4f/pinnacle-desktop/actions/runs/501",
           "created_at": "2026-12-17T00:00:00Z", "updated_at": "2026-12-17T00:01:00Z"}
    job = {"id": 601, "name": "schema-checks", "run_id": 501, "run_attempt": 1, "head_sha": HEAD,
           "status": "completed", "conclusion": "success", "runner_id": 1, "runner_group_id": 1,
           "labels": ["ubuntu-24.04"], "started_at": "2026-12-17T00:00:00Z", "completed_at": "2026-12-17T00:01:00Z",
           "steps": [{"number": 1, "name": "Run pinned schema suite", "status": "completed", "conclusion": "success",
                      "started_at": "2026-12-17T00:00:00Z", "completed_at": "2026-12-17T00:01:00Z"}]}
    prefix = f"{PREFIX}/actions/runs/501"
    return {prefix: run, prefix + "/attempts/1": run,
            prefix + "/attempts/1/jobs": {"total_count": 1, "jobs": [job]},
            prefix + "/artifacts": {"total_count": 0, "artifacts": []}}


class RunTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeAPI(run_control())

    def read(self):
        return gh.read_run(gh.REPOSITORY, 501, 1, self.api, clock_ns=lambda: NOW)

    def test_run_binds_attempt_workflow_and_steps(self):
        result = self.read()
        self.assertTrue(result["complete"], result)
        self.assertEqual((result["runId"], result["attempt"], result["workflowRevision"]), ("501", 1, HEAD))
        self.assertEqual(result["jobs"][0]["steps"][0]["conclusion"], "success")
        self.assertFalse(result["cancelled"])

    def test_cancellation_is_preserved_even_with_successful_job(self):
        self.api.data[f"{PREFIX}/actions/runs/501"]["conclusion"] = "cancelled"
        result = self.read()
        self.assertTrue(result["cancelled"])

    def test_rerun_attempt_mismatch_holds(self):
        self.api.data[f"{PREFIX}/actions/runs/501"]["run_attempt"] = 2
        result = self.read()
        self.assertFalse(result["complete"])
        self.assertIn("run-identity-mismatch", result["gaps"])

    def test_missing_jobs_and_partial_count_hold(self):
        for value in ({"total_count": 1, "jobs": []}, {"total_count": 0, "jobs": []}):
            with self.subTest(value=value):
                self.api.data[f"{PREFIX}/actions/runs/501/attempts/1/jobs"] = value
                self.assertFalse(self.read()["complete"])

    def test_missing_steps_and_wrong_job_commit_hold(self):
        job = self.api.data[f"{PREFIX}/actions/runs/501/attempts/1/jobs"]["jobs"][0]
        job["steps"] = None
        job["head_sha"] = BASE
        result = self.read()
        self.assertFalse(result["complete"])
        self.assertIn("job-steps-incomplete", result["gaps"])
        self.assertIn("job-identity-or-state-mismatch", result["gaps"])

    def test_observer_transport_failure_holds(self):
        self.api.fail.add(f"{PREFIX}/actions/runs/501/attempts/1")
        self.assertFalse(self.read()["complete"])


class TransportTests(unittest.TestCase):
    def test_duplicate_keys_and_nonfinite_json_rejected(self):
        for raw in (b'{"head":"a","head":"b"}', b'{"n":NaN}', b'{"n":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(gh.DiscoveryError):
                gh.decode_json(raw)

    def test_oversized_response_rejected(self):
        with self.assertRaises(gh.DiscoveryError):
            gh.decode_json(b" " * (gh.MAX_RESPONSE_BYTES + 1))

    def test_foreign_host_sensitive_endpoint_and_path_traversal_rejected(self):
        client = gh.GitHubAPI("never-print-this")
        for path in ("https://evil.example/test", f"{PREFIX}/actions/secrets", f"{PREFIX}/issues/%2e%2e/secrets", "//evil.example/repos/test"):
            with self.subTest(path=path), self.assertRaises(gh.DiscoveryError):
                client(path)

    def test_http_client_uses_get_only_and_redacts_failure(self):
        client = gh.GitHubAPI("never-print-this")
        class Failure:
            def open(self, request, timeout):
                self.request = request
                raise urllib.error.HTTPError(request.full_url, 403, "forbidden", {}, io.BytesIO(b"private response"))
        opener = Failure()
        client._opener = opener
        with self.assertRaises(gh.DiscoveryError) as raised:
            client(f"{PREFIX}/pulls/15")
        self.assertEqual(opener.request.method, "GET")
        self.assertEqual(opener.request.full_url, gh.API_ROOT + f"{PREFIX}/pulls/15")
        self.assertEqual(str(raised.exception), "http-403")
        self.assertNotIn("never-print-this", str(raised.exception))

    def test_redirect_denied(self):
        with self.assertRaises(gh.DiscoveryError):
            gh._NoRedirect().redirect_request(None, None, 302, "redirect", {}, "https://evil.example")

    def test_private_write_refuses_git_and_existing_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "run.json"
            gh._write_private(path, {"complete": False})
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with self.assertRaises(FileExistsError):
                gh._write_private(path, {"complete": True})
            (root / ".git").mkdir()
            with self.assertRaises(gh.DiscoveryError):
                gh._write_private(root / "in-git.json", {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
