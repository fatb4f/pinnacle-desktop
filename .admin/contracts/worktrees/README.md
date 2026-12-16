# Disposable worktrees for Pinnacle Desktop

Run from the primary checkout on `main` with Python 3.12 and Git on Linux.
The adapter creates full checkouts beside the repository under
`<checkout>-worktrees/`. It leaves the primary branch and desktop settings alone.
Each command prints a JSON plan unless you add `--apply`.

## Enable automatic cleanup once per clone

Review [the adapter](../../worktrees.py) before installing its local snapshot.

```sh
git fetch origin main
python3 -I .admin/worktrees.py install-hook
python3 -I .admin/worktrees.py install-hook --apply
```

The installer refuses an existing post-merge hook or custom hooks path. It copies
the reviewed adapter into `.git/hooks/post-merge`. No global configuration changes.
To disable or upgrade it, verify the installed copy and move it aside first.
For an existing hook manager, use the manual prune command after a main update.

## Start and verify a task

```sh
topic=feat/123-example
git fetch origin main
python3 -I .admin/worktrees.py integration --topic "$topic" --apply
# Commit the implementation in the printed integration checkout.
# Back in the primary checkout, create the test checkout at that exact commit.
pin=$(git rev-parse --verify "refs/heads/$topic")
python3 -I .admin/worktrees.py test --topic "$topic" --pin "$pin" --apply
git worktree list
```

The integration branch starts at cached `origin/main`. The optional test branch
is `pinnacle-test/<topic>`. Keep that branch local and unchanged. Use a fresh
topic for each task. Existing branches or occupied paths require inspection.
Reuse the checkout across sessions. Store build caches and test artifacts outside
the worktrees if you want automatic cleanup.

## After integration

Before updating main, stop editors, agents and tests writing to these trees.
Protect an active pair with `git worktree lock <path>` on either member.
Git cannot detect every running process. The adapter serializes its own runs.

```sh
git pull --ff-only origin main
# Review held pairs or retry after resolving the reason for a hold.
python3 -I .admin/worktrees.py prune
python3 -I .admin/worktrees.py prune --topic "$topic" --apply
```

On a normal post-merge invocation in the primary checkout the installed hook
automatically checks all managed pairs. A fetch alone does not fire it.
The primary must match cached `origin/main`. The adapter checks both linked
worktrees before removal and repeats checks before each effect. Removal uses
targeted `git worktree remove` in test-first order and preserves both branch refs.

Missing ownership, locks, operations in progress, ignored or untracked files,
local edits, masked index entries, a changed test pin or an unchanged topic
block cleanup. The integration tip and every observed HEAD reflog commit must
be ancestors of the fetched main tip. Squash merges and rewritten commits can
therefore require manual review. A failed check keeps the remaining checkout
and reports a hold. Inspect stale registrations and interrupted creations
separately. No forced cleanup, age-based eviction or remote deletion is used.

## Contracts and Desktop instructions

[main.cue](main.cue) owns the roles, naming, receipt and retirement policy.
[instructions.cue](instructions.cue) supplies [Desktop previews](DESKTOP.md)
and the [repository instructions](../../../AGENTS.md). From this directory,
run with CUE 0.18.0 and Python 3.12.

```sh
python3 project.py
python3 test_worktrees.py -v
```

Use `python3 project.py --write` after a reviewed contract edit. Review the
generated policy block, repository instructions and previews before committing.
The tests use temporary repositories and a local bare remote.

Adapted from Factory's [Git adapter](https://github.com/fatb4f/factory/blob/7654584d203e935fd9ed971884477ac13f1ca4c9/admin/factory_admin/worktrees.py)
and [Desktop previews](https://github.com/fatb4f/factory/blob/785e839d15019b56ba85b391d756aa2a458b865d/compute/desktop-instructions.cue).
The local post-merge hook and named test branch are Pinnacle additions.
