#!/usr/bin/env -S python3 -I
# ruff: noqa: EXE001  # install_hook sets the executable bit on its private copy.
"""Full, named worktrees for Pinnacle. Adapted from Factory admin 7654584d20."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal, NamedTuple, NotRequired, TypedDict

# Begin CUE policy
MAIN = "refs/remotes/origin/main"
PRIMARY = "refs/heads/main"
TOPIC = re.compile(
    r"(integration/([1-9][0-9]*-)?[a-z][a-z0-9_-]*|(feat|fix|docs|chore|contracts|test)/[1-9][0-9]*-[a-z0-9]+(-[a-z0-9]+)*)"
)
FRAGMENT_PREFIX = "fragment/"
NAME = re.compile(r"[a-z][a-z0-9_-]*")
TEST_PREFIX = "pinnacle-test/"
MARK = "pinnacle-worktree-v1"
ORDER = ("test", "fragment", "integration")


class Receipt(TypedDict):
    role: Literal["integration", "test", "fragment"]
    topic: str
    fragment: NotRequired[str]
    branch: NotRequired[str]
    start: str


# End CUE policy


def _git(
    root: Path, *args: str, optional: bool = False, scratch: str | None = None
) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_GRAFT_FILE=os.devnull, GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1"
    )
    if scratch:
        # merge-tree writes objects. A dry run must leave the repository alone.
        env.update(
            GIT_OBJECT_DIRECTORY=scratch,
            GIT_ALTERNATE_OBJECT_DIRECTORIES=json.dumps(
                str(_common(root) / "objects"), ensure_ascii=False
            ),
        )
    run = subprocess.run(
        [
            "git",
            "--no-optional-locks",
            "-C",
            str(root),
            "-c",
            "advice.graftFileDeprecated=false",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.untrackedCache=false",
            *args,
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        env=env,
        check=False,
    )
    if optional and run.returncode == 1:
        return ""
    if run.returncode == 1 and args[0] == "merge-base":
        raise RuntimeError("integration into cached origin/main is unverified")
    if run.returncode:
        raise RuntimeError(f"git {args[0]} failed: {os.fsdecode(run.stderr).strip()}")
    return os.fsdecode(run.stdout).removesuffix("\n")


def _ref(root: Path, ref: str) -> str:
    if ref.startswith("refs/"):
        # rev-parse can silently substitute a similarly named tag.
        for line in _git(
            root, "for-each-ref", "--format=%(refname) %(objectname)", ref
        ).splitlines():
            name, oid = line.split()
            if name == ref:
                return oid
        return ""
    return _git(root, "rev-parse", "--verify", "--quiet", ref, optional=True)


def _common(root: Path) -> Path:
    return Path(_git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))


def _trees(root: Path) -> dict[Path, dict[str, str]]:
    trees = {}
    for record in _git(root, "worktree", "list", "--porcelain", "-z").split("\0\0"):
        if record:
            row = {}
            for field in record.split("\0"):
                key, _, value = field.partition(" ")
                row[key] = value
            trees[Path(row["worktree"])] = row
    return trees


def _marker(path: Path, common: Path) -> Path:
    private = Path(_git(path, "rev-parse", "--absolute-git-dir"))
    if private.resolve().parent != common / "worktrees" or path.resolve() != path:
        raise ValueError("not a linked worktree of this repository")
    backlink = private / (private / "gitdir").read_text().removesuffix("\n")
    if backlink.resolve() != path / ".git":
        raise ValueError("worktree backlink mismatch")
    return private / MARK


def _clean(path: Path) -> None:
    if _git(
        path,
        "status",
        "--porcelain",
        "--ignored",
        "--untracked-files=all",
        "--ignore-submodules=none",
    ):
        raise ValueError("tracked, untracked or ignored changes")
    if any(
        item and (item[0].islower() or item.startswith("S "))
        for item in _git(path, "ls-files", "-v", "-z").split("\0")
    ):
        raise ValueError("assume-unchanged or skip-worktree entries")


def _route(topic):
    slug = topic.split("/")[1]
    issue = slug.split("-")[0]
    return FRAGMENT_PREFIX + (issue + "-" if issue.isdigit() else slug + "/")


def _location(home, topic, role, branch="", *, alternate=False):
    suffix = ""
    if role == "fragment":
        # Recognize both published @name and earlier +fragment+topic+name checkouts.
        suffix = (
            "+" + branch.replace("/", "+")
            if alternate
            else "@" + branch.removeprefix(_route(topic))
        )
    return home / (role + "-" + topic.replace("/", "-") + suffix)


def _matches(topic, branch):
    route = _route(topic)
    name = branch.removeprefix(route)
    return (
        branch.startswith(route)
        and NAME.fullmatch(name)
        and name not in ("main", "integration", "unowned")
    )


def _integration(root, home, topic, trees, tip):
    expected = _location(home, topic, "integration")
    parents = [p for p, t in trees.items() if t.get("branch") == "refs/heads/" + topic]
    if len(parents) != 1 or not parents[0].is_dir():
        raise ValueError("expected a managed integration checkout")
    parent = parents[0]
    if parent == expected:
        _receipt(parent, _common(root), topic, "integration", tip)
    elif (
        os.path.lexists(expected)
        or expected in trees
        or os.path.lexists(_marker(parent, _common(root)))
    ):
        raise ValueError("missing or moved integration worktree")
    return parent


def _check_base(root, home, topic, role, start, tip):
    if _ref(root, MAIN) != tip or not re.fullmatch(f"[0-9a-f]{{{len(tip)}}}", start):
        raise ValueError("expected an immutable, current base pin")
    if role == "integration":
        if start != tip:
            raise ValueError("pin must match cached origin/main")
        return
    trees = _trees(root)
    parent = _integration(root, home, topic, trees, tip)
    if start != _ref(root, "refs/heads/" + topic) or trees[parent]["HEAD"] != start:
        raise ValueError("pin must equal the full local topic commit")
    published = _ref(root, "refs/remotes/origin/" + topic)
    if (
        published or parent != _location(home, topic, "integration")
    ) and published != start:
        raise ValueError("missing or stale published integration base")
    _git(root, "merge-base", "--is-ancestor", tip, start)


def _create(root, home, args, tip):
    topic, role = args.topic, args.action
    branch = TEST_PREFIX + topic if role == "test" else topic
    if role == "fragment":
        branch = (
            args.branch if args.branch is not None else _route(topic) + args.fragment
        )
        if not _matches(topic, branch):
            raise ValueError("expected a fragment name matching the integration topic")
    path = _location(home, topic, role, branch)
    trees = _trees(root)
    alternate = _location(home, topic, role, branch, alternate=True)
    if any(p in trees or os.path.lexists(p) for p in (path, alternate)):
        raise ValueError("path exists or is registered")
    if _ref(root, f"refs/heads/{branch}") or _ref(
        root, f"refs/remotes/origin/{branch}"
    ):
        raise ValueError("existing branch, inspect and reuse the checkout")
    start = args.pin
    _check_base(root, home, topic, role, start, tip)
    receipt = Receipt(role=role, topic=topic, start=start)
    if role == "fragment":
        receipt["fragment"] = branch.removeprefix(_route(topic))
    if args.apply:
        _git(root, "worktree", "add", "--no-track", "-b", branch, str(path), start)
        _check_base(root, home, topic, role, start, tip)
        if (
            _ref(path, "HEAD") != start
            or _git(path, "symbolic-ref", "HEAD") != "refs/heads/" + branch
            or _git(path, "config", "--bool", "core.sparseCheckout", optional=True)
            == "true"
        ):
            raise ValueError("checkout mismatch, inspect unmarked worktree")
        _clean(path)
        with _marker(path, _common(root)).open("x") as marker:
            json.dump(receipt, marker)
    return {
        **receipt,
        "prBase": {"fragment": topic, "integration": "main"}.get(role),
        "branch": branch,
        "path": str(path),
        "applied": args.apply,
    }


def _record(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("duplicate field in worktree record")
    return record


def _receipt(path, common, topic, role, tip, branch=""):
    marker = _marker(path, common)
    if marker.is_symlink() or not marker.is_file() or marker.stat().st_nlink != 1:
        raise ValueError("missing ownership marker")
    record = json.loads(marker.read_bytes(), object_pairs_hook=_record)
    start = record.get("start") if isinstance(record, dict) else None
    expected = Receipt(role=role, topic=topic, start=start)
    if role == "fragment":
        if "@" in path.name:
            expected["fragment"] = branch.removeprefix(_route(topic))
        else:
            expected["branch"] = branch
    if (
        not isinstance(start, str)
        or not re.fullmatch(f"[0-9a-f]{{{len(tip)}}}", start)
        or record != expected
    ):
        raise ValueError("invalid ownership marker")
    return marker, start


class Proof(NamedTuple):
    pin: str
    squash: str
    record: Path
    digest: str


def _squash(root, topic, head, tip, proof, *, expected=None):
    # The caller supplies an authenticated PR observation. Never infer approval
    # from a commit subject, closed PR, matching file list or matching tip tree.
    if (
        proof.resolve() != proof.absolute()
        or not proof.is_file()
        or proof.stat().st_nlink != 1
    ):
        raise ValueError("expected a regular squash record")
    raw = proof.read_bytes()
    if expected and "sha256:" + hashlib.sha256(raw).hexdigest() != expected.digest:
        raise ValueError("retirement digest mismatch")
    obj = json.loads(raw, object_pairs_hook=_record)
    if (
        not isinstance(obj, dict)
        or set(obj)
        != {
            "topic",
            "number",
            "base",
            "head",
            "reviewed",
            "squash",
            "tree",
            "approved",
            "merged",
            "blockers",
        }
        or type(obj["number"]) is not int
        or obj["number"] <= 0
        or obj["topic"] != topic
        or obj["head"] != head
        or obj["reviewed"] != head
        or obj["approved"] is not True
        or obj["merged"] is not True
        or type(obj["blockers"]) is not int
        or obj["blockers"] != 0
        or any(
            not isinstance(obj[k], str)
            or not re.fullmatch(f"[0-9a-f]{{{len(tip)}}}", obj[k])
            for k in ("base", "tree", "squash")
        )
    ):
        raise ValueError("invalid or stale squash record")
    base, landed = obj["base"], obj["squash"]
    if expected and (expected.pin != head or expected.squash != landed):
        raise ValueError("supplied pins contradict squash record")
    _git(root, "merge-base", "--is-ancestor", landed, tip)
    if landed == head:
        raise ValueError("expected a separate squash commit")
    if (
        _git(root, "cat-file", "-t", landed) != "commit"
        or _git(root, "show", "-s", "--format=%P", landed) != base
        or _ref(root, landed + "^{tree}") != obj["tree"]
    ):
        raise ValueError("squash commit has unexpected parent or tree")
    if _ref(root, base + "^{tree}") == obj["tree"]:
        raise ValueError("empty landing")
    with TemporaryDirectory(prefix="pinnacle-merge-") as scratch:
        if (
            _git(root, "merge-tree", "--write-tree", base, head, scratch=scratch)
            != obj["tree"]
        ):
            raise ValueError("squash tree differs from independently merged result")
    if _ref(root, head + "^{tree}") != obj["tree"]:
        raise ValueError("landing differs from tested tree")
    _git(root, "merge-base", "--is-ancestor", base, head)
    return base


def _members(home, topic, trees, parent):
    prefixes = tuple(
        _location(home, topic, "fragment", alternate=alt).name for alt in (False, True)
    )
    candidates = set(trees)
    if home.is_dir():
        candidates.update(home.iterdir())
    fragments = []
    for path in sorted(candidates):
        branch = trees.get(path, {}).get("branch", "").removeprefix("refs/heads/")
        if path.parent == home and path.name.startswith(prefixes):
            if not _matches(topic, branch) or path not in (
                _location(home, topic, "fragment", branch, alternate=alt)
                for alt in (False, True)
            ):
                raise ValueError("missing or unexpected fragment checkout")
            fragments.append((branch, path))
        elif branch.startswith(_route(topic)):
            raise ValueError("fragment worktree moved or unmanaged")
    for role in ORDER:
        if role == "fragment":
            for branch, path in fragments:
                yield role, branch, path
        elif role == "test":
            yield role, TEST_PREFIX + topic, _location(home, topic, role)
        elif parent == _location(home, topic, "integration"):
            yield role, topic, parent


def _history(private, start, head):
    # `git reflog show HEAD` can silently fall back to the branch reflog,
    # losing detached commits. Require a complete linked-worktree log.
    log = private / "logs" / "HEAD"
    if log.resolve() != log or not log.is_file() or log.stat().st_nlink != 1:
        raise ValueError("missing HEAD history")
    if any(other != log for other in log.parent.iterdir()):
        raise ValueError("additional private reflogs require inspection")
    previous = "0" * len(head)
    commits = set()
    with log.open(errors="surrogateescape") as entries:
        for entry in entries:
            old, current, _ = entry.split(" ", 2)
            if (
                not entry.endswith("\n")
                or old != previous
                or (not commits and current != start)
                or not re.fullmatch(f"[0-9a-f]{{{len(head)}}}", current)
            ):
                raise ValueError("incomplete HEAD history")
            previous = current
            commits.add(current)
    if previous != head or not commits:
        raise ValueError("missing HEAD history")
    return commits


def _idle(private):
    pending = (
        "MERGE_HEAD",
        "MERGE_AUTOSTASH",
        "SQUASH_MSG",
        "MERGE_MSG",
        "CHERRY_PICK_HEAD",
        "REVERT_HEAD",
        "REBASE_HEAD",
        "rebase-merge",
        "rebase-apply",
        "sequencer",
        "BISECT_START",
        "BISECT_LOG",
        "BISECT_HEAD",
        "AUTO_MERGE",
        "index.lock",
        "HEAD.lock",
    )
    if any(os.path.lexists(private / f) for f in pending):
        raise ValueError("operation in progress")


def _private_refs(path, private, head):
    if _git(
        path,
        "for-each-ref",
        "--format=%(refname)",
        "refs/worktree",
        "refs/bisect",
        "refs/rewritten",
    ):
        raise ValueError("private worktree refs require inspection")
    if os.path.lexists(private / "ORIG_HEAD"):
        previous = _ref(path, "ORIG_HEAD")
        if not previous:
            raise ValueError("invalid ORIG_HEAD")
        _git(path, "merge-base", "--is-ancestor", previous, head)
    # A one-off fetch need not update any persistent ref.
    fetched = private / "FETCH_HEAD"
    if os.path.lexists(fetched):
        if fetched.is_symlink() or not fetched.is_file():
            raise ValueError("invalid FETCH_HEAD")
        with fetched.open(errors="surrogateescape") as stream:
            commits = {line.partition("\t")[0] for line in stream}
        if any(
            not re.fullmatch(f"[0-9a-f]{{{len(head)}}}", sha) for sha in commits
        ) or (
            commits
            and _git(
                path,
                "rev-list",
                "--max-count=1",
                *commits,
                "--not",
                "--branches",
                "--tags",
                "--remotes",
            )
        ):
            raise ValueError("unaccounted FETCH_HEAD")


def _active(paths):
    # Visible Linux working directories supplement the cooperative Git lock.
    proc = Path("/proc")
    if not proc.is_dir():
        raise ValueError(
            "unsupported platform: /proc unavailable for active-process guard"
        )
    for process in proc.iterdir():
        if not process.name.isdigit():
            continue
        try:
            cwd = (process / "cwd").readlink()
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
        if any(cwd.is_relative_to(path) for path in paths):
            raise ValueError("active process in worktree")


class Member(NamedTuple):
    path: Path
    role: str
    branch: str
    head: str
    start: str
    inode: int
    marker: int
    history: frozenset[str]


def _verify(root, home, topic, tip, proof, retired=()):
    trees = _trees(root)
    if (
        trees.get(root, {}).get("branch") != PRIMARY
        or _ref(root, "HEAD") != tip
        or _ref(root, MAIN) != tip
    ):
        raise ValueError("primary checkout must be on main at cached origin/main")
    common = _common(root)
    _idle(common)
    if _git(root, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("incomplete Git history")
    head = _ref(root, "refs/heads/" + topic)
    if not head:
        raise ValueError("missing local integration branch")
    parent = _integration(root, home, topic, trees, tip)
    if (
        "locked" in trees[parent]
        or "prunable" in trees[parent]
        or trees[parent]["HEAD"] != head
    ):
        raise ValueError("missing, stale or locked worktree")
    if parent != _location(home, topic, "integration"):
        _idle(_marker(parent, common).parent)
        _clean(parent)
    if proof:
        if any(proof.record.resolve().is_relative_to(path) for path in trees):
            raise ValueError("keep retirement evidence outside checkouts")
        base = _squash(root, topic, head, tip, proof.record, expected=proof)
        if _ref(root, "refs/heads/" + TEST_PREFIX + topic) != head:
            raise ValueError("missing or stale test pin")
    else:
        _git(root, "merge-base", "--is-ancestor", head, tip)
    members = []
    for previous in retired:
        if _ref(root, previous.branch) != previous.head or os.path.lexists(
            previous.path
        ):
            raise ValueError("retired checkout or retained branch changed")
    for role, name, path in _members(home, topic, trees, parent):
        row = trees.get(path)
        branch = "refs/heads/" + name
        if role == "test" and row is None and not os.path.lexists(path):
            if any(t.get("branch") == branch for t in trees.values()) or (
                (proof or _ref(root, branch))
                and not any(m.branch == branch for m in retired)
            ):
                raise ValueError("test worktree moved or missing")
            continue
        if not row or "locked" in row or "prunable" in row or not path.is_dir():
            raise ValueError("missing, stale or locked worktree")
        if (
            row.get("branch") != branch
            or Path.cwd().is_relative_to(path)
            or sum(t.get("branch") == branch for t in trees.values()) != 1
        ):
            raise ValueError("unexpected branch or current worktree")
        marker, start = _receipt(path, common, topic, role, tip, name)
        _idle(marker.parent)
        _private_refs(path, marker.parent, head)
        if os.path.lexists(common / (branch + ".lock")):
            raise ValueError("operation in progress")
        if row["HEAD"] != _ref(root, branch) or (
            role != "test" and start == row["HEAD"]
        ):
            raise ValueError("topic unchanged or moved")
        if role == "test" and row["HEAD"] != start:
            raise ValueError("test branch moved from its pin")
        if proof and role == "integration":
            _git(root, "merge-base", "--is-ancestor", start, base)
        _git(root, "merge-base", "--is-ancestor", start, row["HEAD"])
        _git(root, "merge-base", "--is-ancestor", row["HEAD"], head)
        _clean(path)
        history = _history(marker.parent, start, row["HEAD"])
        for commit in history:
            _git(root, "merge-base", "--is-ancestor", commit, head)
        if role == "test" and history != {start}:
            raise ValueError("test checkout left its pin")
        members.append(
            Member(
                path,
                role,
                branch,
                row["HEAD"],
                start,
                path.stat().st_ino,
                marker.stat().st_ino,
                frozenset(history),
            )
        )
    if not members:
        raise ValueError("no managed worktrees for external integration")
    local = _git(
        root, "for-each-ref", "--format=%(refname)", "refs/heads/fragment"
    ).splitlines()
    accounted = {m.branch for m in (*members, *retired)}
    if any(
        b.startswith("refs/heads/" + _route(topic)) and b not in accounted
        for b in local
    ):
        raise ValueError("missing fragment checkout")
    _active({parent, *(m.path for m in members)})
    return (parent, head), members


def _before_remove(root, member, tip, proof, topic, integration):
    # A group scan can take time. Check the target again after its siblings,
    # especially ignored files that plain git worktree remove may discard.
    common = _common(root)
    marker, start = _receipt(
        member.path,
        common,
        topic,
        member.role,
        tip,
        member.branch.removeprefix("refs/heads/"),
    )
    parent, head = integration
    if (
        start != member.start
        or member.path.stat().st_ino != member.inode
        or marker.stat().st_ino != member.marker
        or _ref(root, "refs/heads/" + topic) != head
        or _ref(root, MAIN) != tip
        or _ref(root, "HEAD") != tip
        or _ref(member.path, "HEAD") != member.head
        or _git(member.path, "symbolic-ref", "HEAD") != member.branch
        or _history(marker.parent, member.start, member.head) != member.history
    ):
        raise ValueError("target changed before removal")
    if (
        proof
        and "sha256:" + hashlib.sha256(proof.record.read_bytes()).hexdigest()
        != proof.digest
    ):
        raise ValueError("retirement digest mismatch")
    _private_refs(member.path, marker.parent, head)
    _active({parent, member.path})
    _idle(common)
    _idle(marker.parent)
    if os.path.lexists(common / (member.branch + ".lock")):
        raise ValueError("operation in progress")
    _clean(member.path)


def _prune(root, home, topic, tip, apply, proof):
    topics = [topic] if topic else []
    if not topic:
        for path in _trees(root):
            if path.parent == home and path.name.startswith("integration-"):
                name = path.name.removeprefix("integration-").replace("-", "/", 1)
                if TOPIC.fullmatch(name):
                    topics.append(name)
    results = []
    for name in sorted(topics):
        removed = []
        try:
            integration, members = _verify(root, home, name, tip, proof)
            if apply:
                for i, member in enumerate(members):
                    if _verify(root, home, name, tip, proof, members[:i]) != (
                        integration,
                        members[i:],
                    ):
                        raise ValueError("checkout set or revision changed")
                    _before_remove(root, member, tip, proof, name, integration)
                    _git(root, "worktree", "remove", str(member.path))
                    removed.append(member.path.name)
            results.append(
                {
                    "topic": name,
                    "removed": removed,
                    "state": "retired" if apply else "eligible",
                }
            )
        except (OSError, ValueError, RuntimeError) as exc:
            results.append(
                {"topic": name, "removed": removed, "state": "hold", "reason": str(exc)}
            )
    return results


def install_hook(common, apply):
    if _git(common, "config", "--get", "core.hooksPath", optional=True):
        raise ValueError("custom hooks path, leave existing hook management intact")
    hooks = common / "hooks"
    path = hooks / "post-merge"
    if hooks.is_symlink() or path.is_symlink():
        raise ValueError("existing hook or symlink, refusing to replace")
    if os.path.lexists(hooks) and not hooks.is_dir():
        raise ValueError("existing non-directory hooks entry, refusing to replace")
    if path.is_file():
        if path.read_bytes() == Path(__file__).read_bytes():
            return {"hook": str(path), "applied": False, "status": "current"}
        raise ValueError(
            "installed post-merge hook differs from .admin/worktrees.py; inspect and remove before reinstalling"
        )
    if os.path.lexists(path):
        raise ValueError("existing non-file hook entry, refusing to replace")
    if apply:
        hooks.mkdir(exist_ok=True)
        with path.open("xb") as hook:
            hook.write(Path(__file__).read_bytes())
        path.chmod(0o700)
    return {
        "hook": str(path),
        "applied": apply,
        "status": "installed" if apply else "planned",
    }


def main():
    hook = Path(__file__).name == "post-merge"
    if hook and sys.argv[1:] != ["0"]:
        return 0
    parser = argparse.ArgumentParser(allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    for action in (*ORDER, "prune", "install-hook"):
        sub = actions.add_parser(action, allow_abbrev=False)
        sub.add_argument("--apply", action="store_true")
        if action != "install-hook":
            sub.add_argument("--topic", required=action != "prune")
        if action in ORDER:
            sub.add_argument("--pin", required=True)
        if action == "fragment":
            route = sub.add_mutually_exclusive_group(required=True)
            route.add_argument("--branch")
            route.add_argument("--fragment")
        if action == "prune":
            sub.add_argument("--pin")
            sub.add_argument("--squash")
            sub.add_argument("--squash-record", type=Path)
            sub.add_argument("--record-digest")
    args = parser.parse_args(["prune", "--apply"] if hook else None)
    if getattr(args, "topic", None) is not None and not TOPIC.fullmatch(args.topic):
        raise ValueError("expected an issue topic such as feat/123-example")
    root = Path(_git(Path.cwd(), "rev-parse", "--show-toplevel")).resolve()
    common = _common(root)
    if (
        root / ".git" != common
        or _git(root, "symbolic-ref", "-q", "HEAD", optional=True) != PRIMARY
    ):
        if hook:
            return 0
        raise ValueError("run from the primary checkout on main")
    home = root.with_name(root.name + "-worktrees")
    if home.resolve() != home or any(
        os.path.lexists(p / ".git") for p in (home, *home.parents)
    ):
        raise ValueError(
            "worktree directory must be a separate sibling outside checkouts"
        )
    # Serialize this adapter without creating a lockfile on dry runs.
    fd = os.open(common, os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        tip = _ref(root, MAIN)
        if not tip or _git(root, "cat-file", "-t", tip) != "commit":
            raise ValueError("no cached origin/main commit")
        if args.action == "install-hook":
            result = install_hook(common, args.apply)
        elif args.action == "prune":
            fields = (args.pin, args.squash, args.squash_record, args.record_digest)
            proof = None
            if any(value is not None for value in fields):
                if not args.topic or not all(fields):
                    raise ValueError(
                        "supply --topic, --pin, --squash, --squash-record and --record-digest together"
                    )
                proof = Proof(*fields)
            result = _prune(root, home, args.topic, tip, args.apply, proof)
            if hook and not result:
                return 0
        else:
            result = _create(root, home, args, tip)
        print(json.dumps(result, indent=2))
        return int(
            not hook
            and isinstance(result, list)
            and any(r["state"] == "hold" for r in result)
        )
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError) as error:
        print(f"worktrees: {error}", file=sys.stderr)
        sys.exit(1)
