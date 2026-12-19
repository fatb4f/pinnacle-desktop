# Named worktrees for Pinnacle Desktop

[main.cue](main.cue) owns creation, isolation, local receipts and retirement.
[instructions.cue](instructions.cue) projects [AGENTS.md](../../../AGENTS.md)
and the [Host guide](../../../.agents/AGENTS.md), along with [Desktop previews](DESKTOP.md).
Read the fragment workflow with `cue export . -e instructions.workflow --out text`
from this package. These previews leave personal settings alone.
The [adapter](../../worktrees.py) runs on Linux from the primary checkout on
`main` with Python 3.12 and Git supporting `merge-tree --write-tree`. It prints
a JSON plan by default. Review that plan before adding `--apply`.

## Fragment and integration responsibilities

The [worktrees declaration](../integration/proposals/contract-model/worktrees.cue)
proposes one semantic owner for this package, the adapter, fixtures and outputs.
Integration must approve an ordered offline proposal with topic `contract-model`,
layout `flat` and root `.admin/contracts/integration/proposals/contract-model`.
Its `main.cue`, shared inputs and prerequisite decisions belong to integration.
The [existing example](../integration/examples/demo.cue) is a fixture. For the
published [#Plan](../integration/modules/topology.cue), combine `owns`, `tests`
and `artifacts` into `owns`. The plan adds the declaration path. The proposed
typed interface keeps those lists separate. This first fragment has no prior
fragment dependency. It consumes the existing CUE v0.18.0 template and routes.

- Use one branch and PR per fragment. Correct the same PR after any failure,
  refresh evidence for the new head and recheck affected consumers.
- Merge each reviewed fragment into its integration branch by merge commit.
  Only the final integration PR targets main, by squash. Keep governance
  advisory. A local pass cannot supply approval or trusted OTel evidence.
- Integration owns the proposal, semantic evaluation and promotion history.
  History consumes `worktrees.#SquashRecord`. The observation adapter owns
  GitHub authentication, PR and blocker readback and publication of verified
  landings. It can call `_squash(root, topic, head, tip, proof)` for the local
  Git proof. Its other local inputs are `MAIN`, `_trees`, `_git`, `_ref`,
  `_record` and `_clean`. Declare these implementation dependencies and replay
  the landing and checkout tests when those interfaces change.
- The trusted job owns approved pins, input digests, receipt freshness, OTel
  bindings and the verified archive digest. Keep private job data outside Git.

## Creation and isolation

Fetch before comparing pins. Supply externally approved full commit IDs, even
on dry runs. Reuse any existing checkout. The commands below illustrate **new**
checkouts. Use the returned physical path and `prBase`. Lock each active
checkout with `git worktree lock --reason "active" <path>`.

```sh
topic=integration/contract-model
git fetch origin
python3 -I .admin/worktrees.py integration --topic "$topic" --pin "$approved_main"
# After the integration interfaces and prerequisites are accepted
python3 -I .admin/worktrees.py fragment --topic "$topic" --fragment worktrees \
    --pin "$approved_integration"
# After the fragment PRs land, verify the combined integration commit
python3 -I .admin/worktrees.py test --topic "$topic" --pin "$approved_combined"
```

The integration start must equal cached `origin/main`. Fragment and test pins
must match the checked-out local integration branch, include cached main and
match the cached integration ref when present. An externally managed parent
requires a matching published ref. It is never adopted or removed. A failed
post-creation check leaves the checkout unmarked for inspection.

`--branch fragment/contract-model/worktrees` is equivalent to
`--fragment worktrees`. Existing issue topics and numbered routes such as
`contracts/2-controller` with `fragment/2-control` remain supported. Both the
`@name` and earlier `+fragment+topic+name` marker layouts are recognized.

For **fragment-only** checks, use a separate locked local branch at the exact
PR commit. Verify the full candidate and approved integration base first.
Keep the combined `pinnacle-test/integration/<topic>` checkout independent.
Never commit on a test branch. Keep caches and logs outside all checkouts.

```sh
git merge-base --is-ancestor "$approved_integration" "$candidate"
git worktree add --lock --reason "fragment verification" --no-track \
    -b "pinnacle-test/fragment/contract-model/worktrees-$candidate" "$test_path" "$candidate"
git -C "$test_path" rev-parse HEAD 'HEAD^{tree}'
```

This separate local verification checkout has no managed receipt. Inspect
and retain it independently. It cannot attest to the final combined revision.

## Retirement

Stop writers before unlocking. Lock active trees before any main update.
The optional post-merge hook is a snapshot of the reviewed adapter. To install
it, inspect `python3 -I .admin/worktrees.py install-hook` before repeating
with `--apply`. Existing hooks and custom hook directories are left intact.
Review and move an old snapshot aside before upgrading. A fetch alone never
runs the hook. Manual inspection works without installing it.

```sh
git fetch origin
git pull --ff-only origin main
python3 -I .admin/worktrees.py prune
python3 -I .admin/worktrees.py prune --topic "$topic"
```

Automatic cleanup uses Git ancestry only. Manually select groups with
externally managed parents. Main must match cached origin/main. Every managed
tip and complete private HEAD history must reach integration. Integration
must reach main or satisfy the manual squash proof below.

The adapter checks the entire group again before each removal, then rechecks
the target. It holds on stale registration, missing ownership, changed pins,
locks, interrupted operations, dirty, untracked, ignored or masked files,
private refs, unaccounted fetches and incomplete or extra private logs. Git's
files backend is required for HEAD history. Linux working directories visible
under `/proc` supplement locks. Inaccessible processes and editors with a
different working directory can be invisible. Only the adapter's own runs
are serialized. Stop other writers and use locks to avoid races.

Removal uses ordinary targeted `git worktree remove` in test, fragment and
integration order. All branch refs survive. No force, automatic branch deletion
or age-based eviction. A hold after partial removal requires manual inspection
of remaining checkouts and retained refs. Never replace missing receipts.

### Verified squash

Authenticate the final PR, eligible decision and landing outside this adapter.
When an archive exists, the trusted job must verify the complete event against
the independently stored digest, check repository, route, PR number and tested
revision, then export **only** its `retirement` field to a separate private
file. Otherwise the job must provide the same authenticated observation.
Pin the exact exported bytes separately as `sha256:<lowercase hex>`. The
archive digest covers different bytes. A hash from an untrusted file cannot
establish authority. Missing verification means hold.

`#SquashRecord` requires `topic`, positive PR `number`, identical `head` and
`reviewed`, sole parent `base`, landed `squash`, `tree`, `merged=true`,
`approved=true` and `blockers=0`. Pass all pins together.

```sh
python3 -I .admin/worktrees.py prune --topic "$topic" --pin "$tested_head" \
    --squash "$landed" --squash-record "$retirement" --record-digest "$trusted_digest"
```

The adapter checks the pinned bytes, rejects duplicate or unexpected fields,
requires the unchanged test checkout and verifies a nonempty single-parent
landing in cached main. It independently runs `git merge-tree --write-tree` in
temporary object storage and requires the result and the tested tree to match
the landing. A base outside the tested history requires requalification.
An invalid record never falls back to ancestry.

## Reproduce offline

From the repository root with release CUE v0.18.0 and Python 3.12, run

```sh
cue fmt --check ./.admin/contracts/...
cue vet -c ./.admin/contracts/...
python3 -IB .admin/contracts/worktrees/project.py
python3 -IB .admin/contracts/worktrees/test_worktrees.py -v
python3 -IB .admin/contracts/integration/check.py
```

Use `project.py --write` only after vetting a reviewed contract edit. The suite
uses temporary repositories and a local bare remote. Record the SHA, tree,
versions, outcomes, review state and missing evidence for each candidate.

Adapted from Factory's [Git adapter](https://github.com/fatb4f/factory/blob/7654584d203e935fd9ed971884477ac13f1ca4c9/admin/factory_admin/worktrees.py)
and [Desktop previews](https://github.com/fatb4f/factory/blob/785e839d15019b56ba85b391d756aa2a458b865d/compute/desktop-instructions.cue).
The local post-merge hook and named test branch are Pinnacle additions.
