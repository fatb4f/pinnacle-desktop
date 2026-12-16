#!/usr/bin/env -S python3 -I
"""Full, named worktrees for Pinnacle. Adapted from Factory admin 7654584d20."""

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

# Begin CUE policy
MAIN = "refs/remotes/origin/main"
PRIMARY = "refs/heads/main"
TOPIC = re.compile(r"(integration/[a-z][a-z0-9_-]*|(feat|fix|docs|chore|contracts|test)/[1-9][0-9]*-[a-z0-9]+(-[a-z0-9]+)*)")
INTEGRATION_PREFIX = "integration/"
FRAGMENT_PREFIX = "fragment/"
NAME = re.compile(r"[a-z][a-z0-9_-]*")
TEST_PREFIX = "pinnacle-test/"
MARK = "pinnacle-worktree-v1"
ORDER = ("test", "fragment", "integration")


class Receipt(TypedDict):
    role: Literal["integration", "test", "fragment"]
    topic: str
    fragment: NotRequired[str]
    start: str
# End CUE policy


def _git(root: Path, *args: str, optional: bool = False) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_GRAFT_FILE=os.devnull, GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    run = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(root), "-c", "advice.graftFileDeprecated=false",
         "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false", *args],
        stdin=subprocess.DEVNULL, capture_output=True, env=env, check=False,
    )
    if optional and run.returncode == 1:
        return ""
    if run.returncode == 1 and args[0] == "merge-base":
        raise RuntimeError("integration into cached origin/main is unverified")
    if run.returncode:
        raise RuntimeError(f"git {args[0]} failed: {os.fsdecode(run.stderr).strip()}")
    return os.fsdecode(run.stdout).removesuffix("\n")


def _ref(root: Path, ref: str) -> str:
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
    if _git(path, "status", "--porcelain", "--ignored", "--untracked-files=all",
            "--ignore-submodules=none"):
        raise ValueError("tracked, untracked or ignored changes")
    if any(item and (item[0].islower() or item.startswith("S "))
           for item in _git(path, "ls-files", "-v", "-z").split("\0")):
        raise ValueError("assume-unchanged or skip-worktree entries")


def _location(home, topic, role, fragment=None):
    suffix = "@" + fragment if fragment else ""
    return home / (role + "-" + topic.replace("/", "-") + suffix)


def _branch(topic, role, fragment=None):
    if role == "fragment":
        return FRAGMENT_PREFIX + topic.removeprefix(INTEGRATION_PREFIX) + "/" + fragment
    return topic if role == "integration" else TEST_PREFIX + topic


def _create(root, home, args, tip):
    topic, role = args.topic, args.action
    fragment = getattr(args, "fragment", None)
    if role == "fragment" and (not topic.startswith(INTEGRATION_PREFIX)
                               or not NAME.fullmatch(fragment) or fragment == "main"):
        raise ValueError("expected integration/<topic> and a fragment name")
    branch = _branch(topic, role, fragment)
    path = _location(home, topic, role, fragment)
    if path in _trees(root) or os.path.lexists(path):
        raise ValueError("path exists or is registered")
    if _ref(root, f"refs/heads/{branch}") or _ref(root, f"refs/remotes/origin/{branch}"):
        raise ValueError("existing branch, inspect and reuse the checkout")
    start = tip
    if role in ("test", "fragment"):
        integration = _location(home, topic, "integration")
        info = _trees(root).get(integration, {})
        if info.get("branch") != "refs/heads/" + topic or not integration.is_dir():
            raise ValueError("expected a managed integration checkout")
        _receipt(integration, _common(root), topic, "integration", tip)
        start = args.pin if role == "test" else info["HEAD"]
        if (not re.fullmatch(f"[0-9a-f]{{{len(tip)}}}", start)
                or start != _ref(root, "refs/heads/" + topic)):
            raise ValueError("pin must equal the full local topic commit")
    receipt = Receipt(role=role, topic=topic, start=start)
    if fragment:
        receipt["fragment"] = fragment
    if args.apply:
        _git(root, "worktree", "add", "--no-track", "-b", branch, str(path), start)
        if (_ref(path, "HEAD") != start or _git(path, "symbolic-ref", "HEAD") != "refs/heads/" + branch
                or _git(path, "config", "--bool", "core.sparseCheckout", optional=True) == "true"):
            raise ValueError("checkout mismatch, inspect unmarked worktree")
        with _marker(path, _common(root)).open("x") as marker:
            json.dump(receipt, marker)
    return {**receipt, "prBase": {"fragment": topic, "integration": "main"}.get(role),
            "branch": branch, "path": str(path), "applied": args.apply}


def _receipt(path, common, topic, role, tip, fragment=None):
    marker = _marker(path, common)
    if marker.is_symlink() or not marker.is_file():
        raise ValueError("missing ownership marker")
    record = json.loads(marker.read_text())
    start = record.get("start") if isinstance(record, dict) else None
    expected = Receipt(role=role, topic=topic, start=start)
    if fragment:
        expected["fragment"] = fragment
    if (not isinstance(start, str) or not re.fullmatch(f"[0-9a-f]{{{len(tip)}}}", start)
            or record != expected):
        raise ValueError("invalid ownership marker")
    return marker, start


def _members(home, trees, topic):
    prefix = _location(home, topic, "fragment").name + "@"
    refs = "refs/heads/" + FRAGMENT_PREFIX + topic.removeprefix(INTEGRATION_PREFIX) + "/"
    for role in ORDER:
        if role != "fragment":
            yield role, None
        elif topic.startswith(INTEGRATION_PREFIX):
            for path, row in sorted(trees.items()):
                if path.parent == home and path.name.startswith(prefix):
                    name = path.name[len(prefix):]
                    if not NAME.fullmatch(name) or name == "main":
                        raise ValueError("invalid fragment worktree")
                    yield role, name
                elif row.get("branch", "").startswith(refs):
                    raise ValueError("fragment worktree moved")


def _verify(root, home, topic, tip, squash=None, pin=None):
    trees = _trees(root)
    if (trees.get(root, {}).get("branch") != PRIMARY or _ref(root, "HEAD") != tip
            or _ref(root, MAIN) != tip):
        raise ValueError("primary checkout must be on main at cached origin/main")
    common = _common(root)
    head = _ref(root, "refs/heads/" + topic)
    if not head:
        raise ValueError("missing local integration branch")
    if topic.startswith(INTEGRATION_PREFIX) and not squash:
        raise ValueError("integration topics require explicit squash verification")
    if squash:
        if (pin != head or not re.fullmatch(f"[0-9a-f]{{{len(tip)}}}", squash)
                or _ref(root, "refs/heads/" + TEST_PREFIX + topic) != head):
            raise ValueError("expected full squash SHA and matching integration and test pins")
        _git(root, "merge-base", "--is-ancestor", squash, tip)
        if (_git(root, "cat-file", "-t", squash) != "commit"
                or len(_git(root, "show", "-s", "--format=%P", squash).split()) != 1
                or _ref(root, squash + "^{tree}") != _ref(root, head + "^{tree}")
                or _ref(root, squash + "^^{tree}") == _ref(root, head + "^{tree}")):
            raise ValueError("squash must introduce the exact integration tree")
    else:
        _git(root, "merge-base", "--is-ancestor", head, tip)
    paths = []
    for role, fragment in _members(home, trees, topic):
        path = _location(home, topic, role, fragment)
        row = trees.get(path)
        branch = "refs/heads/" + _branch(topic, role, fragment)
        if role == "test" and row is None and not os.path.lexists(path):
            if any(t.get("branch") == branch for t in trees.values()):
                raise ValueError("test worktree moved")
            continue
        if not row or "locked" in row or "prunable" in row or not path.is_dir():
            raise ValueError("missing, stale or locked worktree")
        if row.get("branch") != branch or Path.cwd().is_relative_to(path):
            raise ValueError("unexpected branch or current worktree")
        marker, start = _receipt(path, common, topic, role, tip, fragment)
        if squash and role == "integration":
            _git(root, "merge-base", "--is-ancestor", start, squash + "^")
        if role == "fragment":
            if row["HEAD"] == start:
                raise ValueError("fragment unchanged")
            _git(root, "merge-base", "--is-ancestor", start, row["HEAD"])
            _git(root, "merge-base", "--is-ancestor", row["HEAD"], head)
        pending = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge",
                   "rebase-apply", "sequencer", "BISECT_START", "index.lock", "HEAD.lock")
        if any(os.path.lexists(marker.parent / f) for f in pending):
            raise ValueError("operation in progress")
        if role == "integration" and (start == head or row["HEAD"] != head):
            raise ValueError("topic unchanged or moved")
        if role == "test" and row["HEAD"] != start:
            raise ValueError("test branch moved from its pin")
        _git(root, "merge-base", "--is-ancestor", start, head)
        _clean(path)
        # Switching away from an unpublished commit can leave only a HEAD reflog.
        commits = set(_git(path, "reflog", "show", "--format=%H", "HEAD").split())
        if not commits:
            raise ValueError("missing HEAD history")
        for commit in commits:
            _git(root, "merge-base", "--is-ancestor", commit, head if squash or role == "fragment" else tip)
        paths.append(path)
    return paths


def _prune(root, home, topic, tip, apply, squash=None, pin=None):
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
            paths = _verify(root, home, name, tip, squash, pin)
            if apply:
                for path in paths:
                    if _verify(root, home, name, tip, squash, pin)[0] != path:
                        raise ValueError("checkout set changed")
                    _git(root, "worktree", "remove", str(path))
                    removed.append(path.name)
            results.append({"topic": name, "removed": removed,
                            "state": "retired" if apply else "eligible"})
        except (OSError, ValueError, RuntimeError) as exc:
            results.append({"topic": name, "removed": removed, "state": "hold", "reason": str(exc)})
    return results


def install_hook(common, apply):
    if _git(common, "config", "--get", "core.hooksPath", optional=True):
        raise ValueError("custom hooks path, leave existing hook management intact")
    hooks = common / "hooks"
    path = hooks / "post-merge"
    if hooks.is_symlink() or os.path.lexists(path):
        raise ValueError("existing hook or symlink, refusing to replace")
    if apply:
        hooks.mkdir(exist_ok=True)
        with path.open("xb") as hook:
            hook.write(Path(__file__).read_bytes())
        path.chmod(0o700)
    return {"hook": str(path), "applied": apply}


def main():
    hook = Path(__file__).name == "post-merge"
    if hook and sys.argv[1:] != ["0"]:
        return 0
    parser = argparse.ArgumentParser(allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ("integration", "fragment", "test", "prune", "install-hook"):
        sub = actions.add_parser(action, allow_abbrev=False)
        sub.add_argument("--apply", action="store_true")
        if action != "install-hook":
            sub.add_argument("--topic", required=action != "prune")
        if action == "fragment":
            sub.add_argument("--fragment", required=True)
        if action == "prune":
            sub.add_argument("--squash")
            sub.add_argument("--pin")
        if action == "test":
            sub.add_argument("--pin", required=True)
    args = parser.parse_args(["prune", "--apply"] if hook else None)
    if getattr(args, "topic", None) is not None and not TOPIC.fullmatch(args.topic):
        raise ValueError("expected integration/<topic> or a legacy issue topic")
    root = Path(_git(Path.cwd(), "rev-parse", "--show-toplevel")).resolve()
    common = _common(root)
    if root / ".git" != common or _git(root, "symbolic-ref", "-q", "HEAD", optional=True) != PRIMARY:
        if hook:
            return 0
        raise ValueError("run from the primary checkout on main")
    home = root.with_name(root.name + "-worktrees")
    if home.resolve() != home or any(os.path.lexists(p / ".git") for p in (home, *home.parents)):
        raise ValueError("worktree directory must be a separate sibling outside checkouts")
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
            if args.squash is not None or args.pin is not None:
                if not (args.topic and args.squash and args.pin):
                    raise ValueError("squash retirement requires --topic, --squash and --pin")
            result = _prune(root, home, args.topic, tip, args.apply, args.squash, args.pin)
            if hook and not result:
                return 0
        else:
            result = _create(root, home, args, tip)
        print(json.dumps(result, indent=2))
        return int(not hook and isinstance(result, list) and any(r["state"] == "hold" for r in result))
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError) as error:
        print(f"worktrees: {error}", file=sys.stderr)
        sys.exit(1)
