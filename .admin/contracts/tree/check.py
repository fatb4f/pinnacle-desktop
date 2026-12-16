"""Project a checkout or the stage-zero Git index into CUE. Never change it."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def working_tree(root, local):
    def visit(folder):
        entries = {}
        for path in sorted(folder.iterdir()):
            name = path.name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink():
                if relative not in local["links"]:
                    raise ValueError(f"symlink at {relative!r}")
                entries[name] = "symlink"
                continue
            if path.is_dir():
                if relative in local["directories"] or name in local["cacheNames"]:
                    continue
                entries[name] = visit(path)
            elif path.is_file():
                if relative != ".git":  # Linked worktree metadata is a file.
                    entries[name] = "file"
            else:
                raise ValueError(f"unsupported entry at {relative!r}")
        return entries

    return visit(root)


def git_index(root, local):
    records = subprocess.check_output(
        ["git", "ls-files", "--stage", "-z"], cwd=root
    )
    tree = {}
    for record in records.decode("utf-8").split("\0"):
        if not record:
            continue
        metadata, path = record.split("\t", 1)
        mode, _, stage = metadata.split()
        if mode not in ("100644", "100755") or stage != "0":
            raise ValueError(f"unsupported Git mode {mode} or stage {stage} at {path!r}")
        entry = tree
        parts = path.split("/")
        for i, name in enumerate(parts[:-1], 1):
            if "/".join(parts[:i]) in local["directories"] or name in local["cacheNames"]:
                raise ValueError(f"tracked local artifact at {path!r}")
            entry = entry.setdefault(name, {})
        entry[parts[-1]] = "file"
    return tree


def check(root, *, index=False, cue="cue"):
    local = json.loads(subprocess.check_output(
        [cue, "export", ".", "-e", "local"], cwd=HERE
    ))
    snapshot = (git_index if index else working_tree)(root, local)
    schema = "#Tree" if index else "#Checkout"
    return subprocess.run(
        [cue, "vet", "-c", ".", "-d", schema, "json:", "-"],
        cwd=HERE, input=json.dumps(snapshot), text=True, check=False,
    ).returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", action="store_true", help="validate staged paths and modes")
    parser.add_argument("--cue", default="cue", help="CUE executable (default: cue on PATH)")
    args = parser.parse_args()
    try:
        sys.exit(check(ROOT, index=args.index, cue=args.cue))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"tree check failed: {exc}")
