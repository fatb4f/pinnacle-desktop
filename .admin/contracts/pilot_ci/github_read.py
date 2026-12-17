"""Read-only GitHub discovery for proposal 11's separately reviewed CI harness.

This module runs in preparation or observation, never in the candidate process.
Its records describe observations; they do not authenticate an observer or grant
approval. A failed, truncated, changing or contradictory inventory stays held.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import time
from typing import Any, Callable
import urllib.error
import urllib.parse
import urllib.request


REPOSITORY = "fatb4f/pinnacle-desktop"
API_ROOT = "https://api.github.com"
PAGE_SIZE = 100
MAX_PAGES = 20
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 32 * 1024 * 1024
MAX_REQUESTS = 256
OID = re.compile(r"[0-9a-f]{40}\Z")
_STATUSES = {"queued", "in_progress", "completed", "waiting", "pending", "requested"}
_CONCLUSIONS = {
    None, "success", "failure", "neutral", "cancelled", "skipped", "timed_out",
    "action_required", "stale", "startup_failure",
}


class DiscoveryError(ValueError):
    """A bounded discovery operation could not establish a complete record."""


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DiscoveryError("duplicate-json-key")
        result[key] = value
    return result


def decode_json(raw: bytes) -> Any:
    """Reject duplicate JSON keys, non-finite numbers and oversized responses."""
    if len(raw) > MAX_RESPONSE_BYTES:
        raise DiscoveryError("response-size-limit")

    def invalid_constant(_: str) -> Any:
        raise DiscoveryError("non-finite-json-number")

    return json.loads(
        raw.decode("utf-8"), object_pairs_hook=_object,
        parse_constant=invalid_constant,
    )


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str,
                         headers: Any, newurl: str) -> None:
        raise DiscoveryError("api-redirect-denied")


class GitHubAPI:
    """Fixed-host HTTPS GET only; credentials never enter output or exceptions."""

    def __init__(self, token: str | None = None) -> None:
        self._token = token
        self._opener = urllib.request.build_opener(_NoRedirect())
        self._bytes = 0
        self._requests = 0

    def __call__(self, path: str) -> Any:
        parsed = urllib.parse.urlsplit(path)
        prefix = f"/repos/{REPOSITORY}/"
        family = parsed.path.removeprefix(prefix).split("/", 1)[0]
        if (
            parsed.scheme or parsed.netloc or parsed.fragment
            or not parsed.path.startswith(prefix)
            or family not in {"pulls", "issues", "branches", "commits", "actions", "milestones", "labels"}
            or ".." in urllib.parse.unquote(parsed.path).split("/")
            or any(ord(c) < 32 for c in path)
        ):
            raise DiscoveryError("api-path-denied")
        if family == "actions" and not parsed.path.startswith(
            (prefix + "actions/runs", prefix + "actions/workflows")
        ):
            raise DiscoveryError("api-path-denied")
        self._requests += 1
        if self._requests > MAX_REQUESTS:
            raise DiscoveryError("request-count-limit")
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "pinnacle-pilot-ci-read-only",
        }
        if self._token:
            headers["Authorization"] = "Bearer " + self._token
        request = urllib.request.Request(API_ROOT + path, headers=headers, method="GET")
        try:
            with self._opener.open(request, timeout=15) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as error:
            raise DiscoveryError(f"http-{error.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise DiscoveryError("api-transport-failed") from None
        self._bytes += len(raw)
        if self._bytes > MAX_TOTAL_BYTES:
            raise DiscoveryError("total-response-size-limit")
        return decode_json(raw)


def _oid(value: Any) -> bool:
    return isinstance(value, str) and bool(OID.fullmatch(value)) and value != "0" * 40


def _positive(value: Any) -> bool:
    return type(value) is int and value > 0


def _load_policy() -> tuple[dict[str, Any], dict[str, Any]]:
    root = Path(__file__).resolve().parent
    profiles = decode_json((root / "profiles.json").read_bytes())
    fixture = decode_json((root / "fixture.json").read_bytes())
    if not isinstance(profiles, dict) or not isinstance(fixture, dict):
        raise DiscoveryError("policy-shape")
    return profiles, fixture


class _Reader:
    def __init__(self, api: Callable[[str], Any]) -> None:
        self.api = api
        self.gaps: list[str] = []

    def gap(self, reason: str) -> None:
        if reason not in self.gaps:
            self.gaps.append(reason)

    def get(self, path: str) -> Any:
        try:
            result = self.api(path)
            # Fake transports and alternate adapters retain the same size and
            # finite-value boundary as the default HTTP implementation.
            if len(json.dumps(result, allow_nan=False).encode()) > MAX_RESPONSE_BYTES:
                raise DiscoveryError("response-size-limit")
            return result
        except Exception as error:
            reason = str(error) if isinstance(error, DiscoveryError) else type(error).__name__
            self.gap(f"read-failed:{path}:{reason}")
            return None

    def record(self, path: str) -> dict[str, Any]:
        value = self.get(path)
        if not isinstance(value, dict):
            self.gap(f"record-missing:{path}")
            return {}
        return value

    def pages(self, path: str, key: str | None = None) -> list[dict[str, Any]]:
        collected: list[dict[str, Any]] = []
        seen: set[int] = set()
        expected_total: int | None = None
        for page in range(1, MAX_PAGES + 1):
            separator = "&" if "?" in path else "?"
            value = self.get(f"{path}{separator}per_page={PAGE_SIZE}&page={page}")
            if key is not None:
                if not isinstance(value, dict) or type(value.get("total_count")) is not int or value["total_count"] < 0:
                    self.gap(f"pagination-shape:{path}")
                    return collected
                total = value["total_count"]
                if total > PAGE_SIZE * MAX_PAGES or (expected_total is not None and total != expected_total):
                    self.gap(f"pagination-total:{path}")
                    return collected
                expected_total = total
                value = value.get(key)
            if not isinstance(value, list) or len(value) > PAGE_SIZE:
                self.gap(f"pagination-shape:{path}")
                return collected
            for item in value:
                if not isinstance(item, dict) or not _positive(item.get("id")):
                    self.gap(f"pagination-item:{path}")
                    return collected
                if item["id"] in seen:
                    self.gap(f"pagination-duplicate:{path}")
                    return collected
                seen.add(item["id"])
                collected.append(item)
            if len(value) < PAGE_SIZE:
                if expected_total is not None and len(collected) != expected_total:
                    self.gap(f"pagination-incomplete:{path}")
                return collected
        self.gap(f"pagination-limit:{path}")
        return collected


def _ns(clock: Callable[[], int], reader: _Reader) -> int:
    try:
        value = clock()
        if not _positive(value):
            raise ValueError("clock")
        return value
    except Exception:
        reader.gap("independent-clock-unavailable")
        return 0


def _identity(pr: dict[str, Any]) -> tuple[Any, ...]:
    head, base = pr.get("head") or {}, pr.get("base") or {}
    return (pr.get("number"), pr.get("state"), pr.get("draft"),
            head.get("sha"), head.get("ref"), base.get("sha"), base.get("ref"),
            (head.get("repo") or {}).get("full_name"),
            (base.get("repo") or {}).get("full_name"),
            (pr.get("user") or {}).get("login"))


def _timestamp(value: Any) -> int | None:
    if not isinstance(value, str) or not value.endswith("Z"):
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return int(parsed.timestamp() * 1_000_000_000)
    except (ValueError, OverflowError):
        return None


def _approvals(reviews: list[dict[str, Any]], author: str, head: str,
               now: int, reader: _Reader) -> list[dict[str, Any]]:
    latest: dict[str, tuple[int, dict[str, Any]]] = {}
    for review in reviews:
        state = review.get("state")
        user = review.get("user") or {}
        login = user.get("login")
        if state == "PENDING":
            continue
        when = _timestamp(review.get("submitted_at"))
        if (state not in {"APPROVED", "CHANGES_REQUESTED", "DISMISSED", "COMMENTED"}
                or not isinstance(login, str) or not login or when is None or when > now
                or not _oid(review.get("commit_id"))):
            reader.gap("review-malformed")
            continue
        if state == "COMMENTED":
            continue
        order = (when, review["id"])
        previous = latest.get(login)
        if previous is None or order > (previous[0], previous[1]["id"]):
            latest[login] = (when, review)
    result = []
    for login, (_, review) in sorted(latest.items()):
        if (login != author and review["state"] == "APPROVED"
                and review["commit_id"] == head
                and review.get("user", {}).get("type") == "User"
                and review.get("author_association") in {"OWNER", "MEMBER", "COLLABORATOR"}):
            result.append({"login": login, "reviewId": review["id"], "head": head,
                           "submittedAt": review["submitted_at"],
                           "authorAssociation": review["author_association"]})
    return result


def _issue_identity(issue: dict[str, Any]) -> dict[str, Any]:
    milestone = issue.get("milestone") or {}
    return {
        "number": issue["number"], "id": issue["id"], "node_id": issue["node_id"],
        "title": issue["title"], "body_sha256": hashlib.sha256(issue["body"].encode()).hexdigest(),
        "state": issue["state"], "labels": sorted(label["id"] for label in issue["labels"]),
        "milestone": milestone.get("id", 0), "pr": "pull_request" in issue,
    }


def _fixture(reader: _Reader, prefix: str, policy: dict[str, Any]) -> bool:
    starting_gaps = len(reader.gaps)
    expected = policy["issues"]
    expected_relations = policy["relations"]
    records: dict[int, dict[str, Any]] = {}
    parents: list[dict[str, Any]] = []
    blocks: list[dict[str, Any]] = []
    reverse: list[dict[str, Any]] = []
    for pin in expected:
        number = pin["number"]
        issue = reader.record(f"{prefix}/issues/{number}")
        records[number] = issue
        try:
            if _issue_identity(issue) != pin:
                reader.gap(f"fixture-identity:{number}")
        except (KeyError, TypeError, AttributeError):
            reader.gap(f"fixture-malformed:{number}")
        subissues = reader.pages(f"{prefix}/issues/{number}/sub_issues")
        blocked_by = reader.pages(f"{prefix}/issues/{number}/dependencies/blocked_by")
        blocking = reader.pages(f"{prefix}/issues/{number}/dependencies/blocking")
        for collection in (subissues, blocked_by, blocking):
            for item in collection:
                matching = [x for x in expected if x["number"] == item.get("number")]
                try:
                    if len(matching) != 1 or _issue_identity(item) != matching[0]:
                        reader.gap(f"fixture-reference:{number}")
                except (KeyError, TypeError, AttributeError):
                    reader.gap(f"fixture-reference:{number}")
        parents.extend({"kind": "parent", "source": number, "target": x.get("number")} for x in subissues)
        blocks.extend({"kind": "blocks", "source": x.get("number"), "target": number} for x in blocked_by)
        reverse.extend({"kind": "blocks", "source": number, "target": x.get("number")} for x in blocking)
        summary = issue.get("sub_issues_summary") or {}
        dep = issue.get("issue_dependencies_summary") or {}
        if summary.get("total") != len(subissues) or dep.get("total_blocked_by") != len(blocked_by) or dep.get("total_blocking") != len(blocking):
            reader.gap(f"fixture-count:{number}")
    sort = lambda edges: sorted(edges, key=lambda e: (str(e["kind"]), str(e["source"]), str(e["target"])))
    if sort(parents + blocks) != sort(expected_relations) or sort(blocks) != sort(reverse):
        reader.gap("fixture-relations")
    for number, issue in records.items():
        expected_parent = [x["source"] for x in expected_relations if x["kind"] == "parent" and x["target"] == number]
        actual_parent = issue.get("parent_issue_url")
        wanted = API_ROOT + f"{prefix}/issues/{expected_parent[0]}" if expected_parent else None
        if actual_parent != wanted:
            reader.gap(f"fixture-parent:{number}")
    milestone_pin = policy["milestone"]
    milestone = reader.record(f"{prefix}/milestones/{milestone_pin['number']}")
    for key in ("number", "id", "node_id", "title", "state"):
        if milestone.get(key) != milestone_pin[key]:
            reader.gap("fixture-milestone")
    members = reader.pages(f"{prefix}/issues?milestone={milestone_pin['number']}&state=all")
    if sorted(item.get("number", -1) for item in members) != sorted(milestone_pin["members"]):
        reader.gap("fixture-members")
    for item in members:
        matching = [x for x in expected if x["number"] == item.get("number")]
        try:
            if len(matching) != 1 or _issue_identity(item) != matching[0]:
                reader.gap("fixture-member-identity")
        except (KeyError, TypeError, AttributeError):
            reader.gap("fixture-member-identity")
    if milestone.get("open_issues") != len(members) or milestone.get("closed_issues") != 0:
        reader.gap("fixture-milestone-count")
    labels = reader.pages(f"{prefix}/labels")
    for label in policy["labels"]:
        matches = [item for item in labels if item.get("id") == label["id"]]
        if len(matches) != 1 or any(matches[0].get(k) != label[k] for k in ("id", "node_id", "name")):
            reader.gap("fixture-labels")
    return len(reader.gaps) == starting_gaps


def _read_snapshot(repository: str, pr: int, api: Callable[[str], Any] | None = None,
                  *, expected_base: str | None = None, expected_head: str | None = None,
                  clock_ns: Callable[[], int] = time.time_ns) -> dict[str, Any]:
    """Observe fixed-profile PR and graph identities; omissions always hold.

    ``api`` is a trusted GET transport accepting a relative GitHub REST path.
    Supplying a fake transport is supported for offline adversarial tests only.
    Expected pins come from the protected caller, never from candidate output.
    """
    reader = _Reader(api or GitHubAPI(os.environ.get("GH_TOKEN")))
    result: dict[str, Any] = {
        "repository": repository, "pr": pr, "base": "", "head": "", "tree": "",
        "baseTree": "", "baseRef": "", "headRef": "", "complete": False,
        "gaps": reader.gaps, "approvals": [], "fixtureIntact": False, "observedNs": 0,
        "drafts": {}, "workflows": [], "aggregatePr": None,
    }
    if repository != REPOSITORY or type(pr) is not int or pr not in {15, 16, 17}:
        reader.gap("profile-identity")
        result["observedNs"] = _ns(clock_ns, reader)
        return result
    try:
        profiles, fixture = _load_policy()
        profile = profiles[str(pr)]
        if profile["repository"] != repository or profile["pr"] != pr:
            raise DiscoveryError("profile-identity")
    except Exception:
        reader.gap("trusted-policy-unavailable")
        result["observedNs"] = _ns(clock_ns, reader)
        return result
    if not _oid(expected_head) or not _oid(expected_base):
        reader.gap("expected-pins-missing")
    if expected_base != profile["approvedBase"]:
        reader.gap("base-outside-profile")
    prefix = f"/repos/{repository}"
    candidate = reader.record(f"{prefix}/pulls/{pr}")
    head = candidate.get("head") or {}
    base = candidate.get("base") or {}
    result.update({"head": head.get("sha", ""), "base": base.get("sha", ""),
                   "baseRef": base.get("ref", ""), "headRef": head.get("ref", "")})
    if result["head"] != expected_head:
        reader.gap("head-mismatch")
    if result["base"] != expected_base:
        reader.gap("base-mismatch")
    if base.get("ref") != profile["baseRef"] or head.get("ref") != profile["headRef"]:
        reader.gap("profile-ref-mismatch")
    if any((part.get("repo") or {}).get("full_name") != repository for part in (head, base)):
        reader.gap("repository-mismatch")
    if candidate.get("number") != pr or candidate.get("state") != "open" or candidate.get("draft") is not True or candidate.get("merged") is not False:
        reader.gap("candidate-state")
    for name, ref in (("head", head), ("base", base)):
        sha = ref.get("sha")
        if not _oid(sha):
            reader.gap(f"{name}-invalid")
            continue
        commit = reader.record(f"{prefix}/commits/{sha}")
        tree = ((commit.get("commit") or {}).get("tree") or {}).get("sha")
        if commit.get("sha") != sha or not _oid(tree):
            reader.gap(f"{name}-tree-invalid")
        else:
            result["tree" if name == "head" else "baseTree"] = tree
        branch_name = profile["headRef" if name == "head" else "baseRef"]
        branch = reader.record(f"{prefix}/branches/{urllib.parse.quote(branch_name, safe='')}")
        if branch.get("name") != branch_name or (branch.get("commit") or {}).get("sha") != sha:
            reader.gap(f"{name}-branch-changed")
    reviews = reader.pages(f"{prefix}/pulls/{pr}/reviews")
    reader.pages(f"{prefix}/pulls/{pr}/comments")
    reader.pages(f"{prefix}/issues/{pr}/comments")
    all_prs = reader.pages(f"{prefix}/pulls?state=all")
    for number in (15, 16, 17):
        direct = candidate if number == pr else reader.record(f"{prefix}/pulls/{number}")
        matches = [row for row in all_prs if row.get("number") == number]
        if len(matches) != 1 or _identity(matches[0]) != _identity(direct):
            reader.gap(f"pull-inventory-mismatch:{number}")
        if direct.get("state") != "open" or direct.get("draft") is not True or direct.get("merged") is not False:
            reader.gap(f"draft-state:{number}")
        result["drafts"][str(number)] = direct.get("draft") is True
    aggregate = [row for row in all_prs if (row.get("head") or {}).get("ref") == profile["baseRef"] and row.get("state") == "open"]
    if len(aggregate) > 1:
        reader.gap("duplicate-integration-pr")
    if aggregate:
        result["aggregatePr"] = aggregate[0].get("number")
    advisory = reader.record(f"{prefix}/issues/9")
    if advisory.get("number") != 9 or advisory.get("state") != "open" or not isinstance(advisory.get("body"), str):
        reader.gap("advisory-context-unavailable")
    result["advisoryDigest"] = hashlib.sha256(advisory.get("body", "").encode()).hexdigest() if isinstance(advisory.get("body"), str) else ""
    try:
        result["fixtureIntact"] = _fixture(reader, prefix, fixture)
    except Exception:
        reader.gap("fixture-policy-or-response-malformed")
    workflows = reader.pages(f"{prefix}/actions/workflows", "workflows")
    result["workflows"] = [{key: item.get(key) for key in ("id", "name", "path", "state")} for item in workflows]
    if any(not isinstance(item.get("path"), str) or item.get("state") not in {"active", "deleted", "disabled_fork", "disabled_inactivity", "disabled_manually"} for item in workflows):
        reader.gap("workflow-record-malformed")
    final_candidate = reader.record(f"{prefix}/pulls/{pr}")
    if _identity(final_candidate) != _identity(candidate):
        reader.gap("candidate-changed-during-discovery")
    for name, ref_name, pin in (("head", profile["headRef"], expected_head), ("base", profile["baseRef"], expected_base)):
        branch = reader.record(f"{prefix}/branches/{urllib.parse.quote(ref_name, safe='')}")
        if branch.get("name") != ref_name or (branch.get("commit") or {}).get("sha") != pin:
            reader.gap(f"{name}-branch-changed")
    final_reviews = reader.pages(f"{prefix}/pulls/{pr}/reviews")
    if final_reviews != reviews:
        reader.gap("reviews-changed-during-discovery")
    result["observedNs"] = _ns(clock_ns, reader)
    author = (candidate.get("user") or {}).get("login")
    if not isinstance(author, str) or not author:
        reader.gap("candidate-author-missing")
    else:
        result["approvals"] = _approvals(final_reviews, author, result["head"], result["observedNs"], reader)
    result["profileEnabled"] = profile.get("enabled") is True
    result["complete"] = not reader.gaps
    return result


def read_snapshot(repository: str, pr: int, api: Callable[[str], Any] | None = None,
                  *, expected_base: str | None = None, expected_head: str | None = None,
                  clock_ns: Callable[[], int] = time.time_ns) -> dict[str, Any]:
    """Fail closed even for structurally malformed authenticated API data."""
    try:
        return _read_snapshot(repository, pr, api, expected_base=expected_base,
                              expected_head=expected_head, clock_ns=clock_ns)
    except Exception as error:
        return {"repository": repository, "pr": pr, "base": "", "head": "", "tree": "",
                "baseTree": "", "baseRef": "", "headRef": "", "complete": False,
                "gaps": [f"malformed-discovery:{type(error).__name__}"], "approvals": [],
                "fixtureIntact": False, "observedNs": 0, "drafts": {}, "workflows": [],
                "aggregatePr": None, "profileEnabled": False}


def _read_run(repository: str, run_id: int, attempt: int,
             api: Callable[[str], Any] | None = None,
             *, clock_ns: Callable[[], int] = time.time_ns) -> dict[str, Any]:
    """Read run/attempt provenance and jobs without trusting candidate artifacts."""
    reader = _Reader(api or GitHubAPI(os.environ.get("GH_TOKEN")))
    result: dict[str, Any] = {"repository": repository, "runId": str(run_id), "attempt": attempt,
                              "complete": False, "gaps": reader.gaps, "jobs": [], "artifacts": [],
                              "cancelled": False, "observedNs": 0, "workflowRevision": ""}
    if repository != REPOSITORY or not _positive(run_id) or not _positive(attempt):
        reader.gap("run-identity-invalid")
        result["observedNs"] = _ns(clock_ns, reader)
        return result
    prefix = f"/repos/{repository}/actions/runs/{run_id}"
    current = reader.record(prefix)
    run = reader.record(f"{prefix}/attempts/{attempt}")
    for value in (current, run):
        if value.get("id") != run_id or value.get("run_attempt") != attempt or not _oid(value.get("head_sha")) or not _positive(value.get("workflow_id")):
            reader.gap("run-identity-mismatch")
        if (value.get("repository") or {}).get("full_name") != repository:
            reader.gap("run-repository-mismatch")
    if any(current.get(k) != run.get(k) for k in ("head_sha", "workflow_id", "path", "event", "head_branch")):
        reader.gap("run-attempt-mismatch")
    result.update({"workflowRevision": run.get("head_sha", ""), "workflowId": run.get("workflow_id"),
                   "workflowPath": run.get("path"), "event": run.get("event"),
                   "headBranch": run.get("head_branch"), "status": run.get("status"),
                   "conclusion": run.get("conclusion"), "url": run.get("html_url"),
                   "createdAt": run.get("created_at"), "updatedAt": run.get("updated_at")})
    if run.get("status") not in _STATUSES or run.get("conclusion") not in _CONCLUSIONS or not isinstance(run.get("path"), str):
        reader.gap("run-state-malformed")
    jobs = reader.pages(f"{prefix}/attempts/{attempt}/jobs", "jobs")
    if not jobs:
        reader.gap("run-jobs-missing")
    for job in jobs:
        if job.get("run_id") != run_id or job.get("head_sha") != run.get("head_sha") or job.get("status") not in _STATUSES or job.get("conclusion") not in _CONCLUSIONS:
            reader.gap("job-identity-or-state-mismatch")
        if "run_attempt" in job and job["run_attempt"] != attempt:
            reader.gap("job-attempt-mismatch")
        steps = job.get("steps")
        if not isinstance(steps, list) or len(steps) > 200 or (not steps and job.get("status") == "completed"):
            reader.gap("job-steps-incomplete")
            steps = []
        numbers: set[int] = set()
        normalized_steps = []
        for step in steps:
            if not isinstance(step, dict) or not _positive(step.get("number")) or step["number"] in numbers or step.get("status") not in _STATUSES or step.get("conclusion") not in _CONCLUSIONS:
                reader.gap("job-step-malformed")
                continue
            numbers.add(step["number"])
            normalized_steps.append({key: step.get(key) for key in ("number", "name", "status", "conclusion", "started_at", "completed_at")})
        result["jobs"].append({**{key: job.get(key) for key in ("id", "name", "run_id", "head_sha", "status", "conclusion", "started_at", "completed_at", "runner_id", "runner_group_id", "labels")}, "steps": normalized_steps})
    artifacts = reader.pages(f"{prefix}/artifacts", "artifacts")
    result["artifacts"] = [{key: item.get(key) for key in ("id", "name", "digest", "expired", "size_in_bytes", "created_at", "expires_at")} for item in artifacts]
    final = reader.record(prefix)
    if any(final.get(key) != current.get(key) for key in ("id", "head_sha", "run_attempt", "workflow_id")):
        reader.gap("run-changed-during-discovery")
    result["cancelled"] = any(value.get("conclusion") == "cancelled" for value in (current, run, final, *jobs))
    result["observedNs"] = _ns(clock_ns, reader)
    result["complete"] = not reader.gaps
    return result


def read_run(repository: str, run_id: int, attempt: int,
             api: Callable[[str], Any] | None = None,
             *, clock_ns: Callable[[], int] = time.time_ns) -> dict[str, Any]:
    """Read a run without converting API corruption into successful discovery."""
    try:
        return _read_run(repository, run_id, attempt, api, clock_ns=clock_ns)
    except Exception as error:
        return {"repository": repository, "runId": str(run_id), "attempt": attempt,
                "complete": False, "gaps": [f"malformed-run:{type(error).__name__}"],
                "jobs": [], "artifacts": [], "cancelled": False,
                "observedNs": 0, "workflowRevision": ""}


def _write_private(path: Path, data: dict[str, Any]) -> None:
    parent = path.parent.resolve()
    if any((ancestor / ".git").exists() for ancestor in (parent, *parent.parents)):
        raise DiscoveryError("output-must-be-outside-git")
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(parent / path.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        json.dump(data, output, indent=2, sort_keys=True, allow_nan=False)
        output.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    snapshot = subcommands.add_parser("snapshot")
    snapshot.add_argument("--pr", type=int, required=True)
    snapshot.add_argument("--base", required=True)
    snapshot.add_argument("--head", required=True)
    snapshot.add_argument("--output", type=Path, required=True)
    run = subcommands.add_parser("run", aliases=["observe"])
    run.add_argument("--run-id", type=int, required=True)
    run.add_argument("--attempt", type=int, required=True)
    run.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "snapshot":
        result = read_snapshot(REPOSITORY, args.pr, expected_base=args.base, expected_head=args.head)
    else:
        result = read_run(REPOSITORY, args.run_id, args.attempt)
    try:
        _write_private(args.output, result)
    except (OSError, DiscoveryError) as error:
        parser.exit(2, f"private-output-failed:{type(error).__name__}\n")
    print(json.dumps({"complete": result["complete"], "gaps": result["gaps"]}, sort_keys=True))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
