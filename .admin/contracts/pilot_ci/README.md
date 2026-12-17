# Hosted pilot qualification for proposal 11

Owning proposal: [#11](https://github.com/fatb4f/pinnacle-desktop/issues/11).
First candidate: [schema PR #15 / fragment #12](https://github.com/fatb4f/pinnacle-desktop/pull/15).
This package supplies the harness independently of the pilot code it evaluates.
The implementation starts at the pilot integration revision. It does not merge,
modify or import a later pilot fragment to qualify #15.

## Contract and boundaries

`main.cue` is the generated public entrypoint. `modules/architecture.cue` owns
the registry; `profiles.cue` owns required commands and suite inventories;
`evidence.cue` owns request/binding/observation constraints and hold reasons.
`toolchain.cue` and `fixture.cue` pin tool inputs and public fixture identities.
`project.py` uses the landed function-template projector and produces strict
Pydantic interfaces, profiles, tool inputs and fixture data. Validate CUE before
regenerating these outputs. No policy is selected from candidate file presence.

| Profile | Required checks | Pilot unittest inventory | Execution state |
| --- | ---: | ---: | --- |
| #15 schema | 12 | 3 schema methods | Implemented; hosted admission still requires independent trust |
| #16 adapter | 14 | 3 schema + 5 controller + 15 GitHub IO | Pending; runner refuses execution |
| #17 verification | 17 | Previous 23 + 11 qualification, then campaign save/verify | Pending; runner refuses execution |

The #15 profile checks checkout and index layout, 10 layout regressions, template
vetting and its full checker, worktree projections and 14 lifecycle regressions,
testing-contract vetting and checker, and the three required pilot commands:

```sh
cd .admin/contracts/pilot
cue vet -c ./...
python3 -IB project.py
python3 -B -m unittest -v test_schema
```

The baseline template checker includes its 25 promotion tests and independent
catalog/function/regeneration controls. The testing checker includes its own
offline model and coverage controls. These are distinct from a live desktop
observation. The lifecycle regressions use temporary test repositories; this
package never installs a hook in the working repository or changes Desktop.

Required suite files and named tests are fixed in the profile. Missing files,
removed or additional test methods, zero tests, skipped tests, duplicate results,
nonzero exits, timeouts and contradictory success transcripts fail the runner.
Test output alone cannot authenticate execution or establish promotion eligibility.

## Reconciled pins and proposal status

| Surface | Commit | Tree |
| --- | --- | --- |
| Main | `2889b2d50600e1c66e8e9e9b0c2f88b68cb98c67` | `3098b2f8a4b28204ae0bd31bbf3a1a021fd451ec` |
| Pilot integration / configured base | `a737d267c26fd9de1f4fe01f032f99a695e5c4b8` | `0865f2055bbc901f25267ab600924680bd981bfb` |
| #15 | `e40ae153f8402a31f4fa7147cc8a2576155aec21` | `26c34e7a6384085fa831884e67312d69a41c59b5` |
| #16 | `225ab5334766e9dd080456bb8faffce5cf5d0579` | `dee68731443492d2fcf2d29fb46534fbcce9573c` |
| #17 | `f009243d59629b0ab62e1fe6c6830334a5ff0b6f` | `801790820606267e57da6027ae59e82135c2b21d` |

These are public source pins, not private run bindings or approval records.
The profile field `approvedBase` is the base a reviewer must approve; its presence
does not manufacture that approval. The live guide paths `.agents/AGENTS.md` and
`agents/AGENTS.md` were absent at this main revision. Root `AGENTS.md` is the
landed fallback. The more detailed guide supplied in the task also applies to
this work; no repository instruction or account setting is rewritten here.

Main is an ancestor of integration; integration is an ancestor of #15; #15 is
an ancestor of #16; #16 is an ancestor of #17. The four baseline directories
`worktrees`, `tree`, `template`, and `testing` are identical at these revisions.
The runner rejects candidate changes to those baseline authorities until a new
profile is reviewed. #8 and #54–56 are separate, unlanded proposals. #9 remains
advisory. Their proposed CI APIs and retirement behavior are not dependencies.

Existing #15 layout run
[49974742563](https://github.com/fatb4f/pinnacle-desktop/actions/runs/49974742563)
checked synthetic merge `654bf87c523e1b21d4b63addea61777182fcc7be`, whose tree equals
the #15 tree. This harness explicitly checks out the PR head instead of relying
on that equivalence. A changed head or integration base requires fresh discovery,
review of affected fixed inventories, and a completely new run.

## Local reproduction

Use a new named implementation checkout at the configured integration commit.
Keep the harness on its own branch. After committing it, create two separately
named and locked test checkouts: one for the full harness commit and one for the
full #15 commit. Never commit on either test branch. Preserve any older locked
trees in place. The landed worktree adapter always starts from `origin/main`, so
the task's explicit pilot-integration base requires ordinary `git worktree add`
for this topology rather than that adapter's integration command.

```sh
git fetch --no-prune origin
git worktree add --lock --reason 'Hosted harness implementation' \
  -b contracts/11-hosted-pilot ../pilot-harness-work \
  a737d267c26fd9de1f4fe01f032f99a695e5c4b8
# Apply/review the supplied patch there; commit only in the implementation tree.
# HARNESS_COMMIT is the resulting full commit, approved separately for hosting.
git worktree add --lock --reason 'Pinned harness tests; never commit' \
  -b pinnacle-test/11-hosted-harness ../pilot-harness-test "$HARNESS_COMMIT"
git worktree add --lock --reason 'Pinned schema candidate; never commit' \
  -b pinnacle-test/15-hosted-schema ../pilot-schema-test \
  e40ae153f8402a31f4fa7147cc8a2576155aec21
```

Install Python 3.12.16 in a separate environment outside either checkout, then
install the hash-locked `requirements-schema.txt` with
`python3 -m pip install --only-binary=:all: --require-hashes -r ...`.
`tools.json` supplies the official CUE v0.18.0 archive URL, archive SHA-256 and
executable SHA-256. Verify both and put that executable on PATH. The harness
measures actual Python, CUE, Git and installed dependency bytes. Hashes in the
requirements lock cover all five exact package versions, including Pydantic
2.14.4. Caches and environments stay outside Git.

From the locked harness checkout, using that Python and CUE:

```sh
cd .admin/contracts/pilot_ci
cue vet -c ./...
python3 -IB project.py
python3 -B -m unittest -v test_verify test_github_read test_runner test_observe
```

Use absolute paths for the following variables. `PRIVATE_PARENT` already exists
outside Git with mode 0700; `PRIVATE_RUN` must not already exist. `RUN_ID` is a
new identifier; old captures never establish admission for this run.

```sh
python3 -IB "$HARNESS/.admin/contracts/pilot_ci/runner.py" \
  --candidate "$SCHEMA_TEST" --pr 15 \
  --base a737d267c26fd9de1f4fe01f032f99a695e5c4b8 \
  --head e40ae153f8402a31f4fa7147cc8a2576155aec21 \
  --run-dir "$PRIVATE_RUN" --run-id "$RUN_ID" --attempt 1 \
  --backend local --python "$PYTHON" --cue "$CUE"

python3 -IB "$HARNESS/.admin/contracts/pilot_ci/verify.py" \
  "$PRIVATE_RUN/target.json" "$PRIVATE_RUN/observations.otlp.json" \
  "$PRIVATE_RUN/measurements.json"
```

The runner exits 0 only for the complete successful fixed profile, 1 for failed
checks, and 2 for invalid inputs/preconditions. The verifier exits 1/HOLD because
local execution does not establish hosted provenance, approvals or an observer
anchor. It exposes no CLI flag to self-authenticate or replace the clock.
Local mode uses a fresh environment and private output capture, but is **not a
security sandbox**; use it only for inspected source. Its binding says `local`.

Each target records PR head, tested tree, base, repository, profile, CUE contract
and whole-artifact SHA-256 manifests, toolchain digest, harness digest, workflow
revision, run identity and attempt. The index is compared to the commit, and
actual file bytes/modes are compared to Git blobs independently of `git status`,
including files masked by skip-worktree or `core.fileMode`. Recheck after every
command. A mutation fails the run and leaves the checkout intact for inspection.

## Hosted activation without a pilot merge

The new workflow is `.github/workflows/pilot-hosted.yml`. It has only an allowlisted
`push` trigger on `ci/pilot-hosted-15`. An independent reviewer must first review
the exact full harness commit, configured base and head, action pins, dependency
inputs and isolation boundary. Only after that authorization, activate it with:

```sh
git push origin "$HARNESS_COMMIT":refs/heads/ci/pilot-hosted-15
```

This creates/updates the separate harness branch; it changes no pilot PR head,
main or integration. There is no preliminary merge, duplicate issue or PR.
Do not force-push if the activation branch already exists; inspect its ancestry
and review the new commit first. Initial activation deliberately does not depend
on a `workflow_dispatch` file being registered on default main.

All actions are pinned to full commits verified in their upstream repositories.
Both jobs have explicit read-only GitHub permissions and no persisted checkout
credentials. Each uses a fresh hosted runner and separate locked named harness
and candidate checkouts. No privileged trigger, secrets, signing, write token,
Docker socket or host environment is exposed to candidate execution.

The execution job validates the harness, freshly reads the whole pilot graph,
reviews, PR identities and workflow inventory, then builds a tool image from a
digest-pinned official Python image, a checksum-verified CUE executable, and
hash-locked Python wheels. Git is installed using authenticated Debian package
metadata; its actual version and executable bytes are measured, so this image
build is not claimed to be bit-reproducible across repository updates. The image
ID is bound to the observation. No cache is restored from candidate execution.

Each candidate command runs in a fresh nonroot container with no network,
read-only source/Git mounts, a read-only root filesystem, dropped capabilities,
no-new-privileges, bounded processes/memory/CPU, and an isolated temporary
filesystem. Only the trusted host wrapper measures results and emits OTLP.
The fixed CUE profile permits executable scratch space only for `worktrees.tests`,
whose disposable repositories exercise their own temporary Git hooks. Its tmpfs
uses explicit `exec,nosuid,nodev`; every other check uses explicit
`noexec,nosuid,nodev`. Candidate source and Git storage remain read-only in both
cases. Docker otherwise adds `noexec` by default even when `rw` is specified.
Candidate stdout is bounded, saved privately and never forwarded to GitHub's
workflow-command parser. Only normalized evidence and log digests are uploaded,
with one-day retention; raw logs stay outside the artifact and Git.

The observer job reads only the reviewed harness and candidate bytes for
measurement. It never executes candidate code. It reacquires the current head,
base, reviews, graph, Actions run/attempt/job/step metadata and artifact identity;
compares those with its own source measurements; and checks every required
observation exactly once using its own clock. Missing output, cancellation,
partial discovery, stale evidence or any mismatch holds. A passing execution job
does not override that decision. Downloaded JSON is treated as untrusted data.

## What remains a HOLD

The supplied workflow has **no commissioned trusted observer or durable external
replay service**, and this change contains no independent exact-candidate/base or
harness approval. `observe.py` therefore preserves an explicit hosted HOLD even
when the execution job passes. This is a review boundary, not a workflow error
to suppress. Installing an observer trust anchor is separate work and is not
authorized by a green candidate job or by a saved receipt.

`verify.py` independently implements the evidence rules. Its default API and CLI
cannot accept candidate assertions of trust. A future separately reviewed adapter
can use its authenticated observer port with independently verified facts and an
atomic, caller-owned replay ledger outside Git. Tests exercise that port only
with clearly synthetic controls. Exactly one profile-15 positive control may
exercise eligibility; pending #16/#17 controls still hold. Every verdict keeps
`pilotDecision: "hold"`, including any separate hosted eligibility decision.

Profiles #16/#17 are specified but disabled and unexecuted here. Enabling #17
also requires its own pinned Hypothesis 6.177.0 environment and a newly created
private candidate-state directory shared by its `qualification.py --save` and
`--verify` steps. Do not reuse that fragment's code, receipts or earlier campaign
to qualify #15. The runner refuses these pending profiles until their tool and
execution paths are independently implemented and exercised.

Later fragment merges require independent approval and fresh evidence in order
#15 → #16 → #17, with merge-commit parentage/tree/ancestry checked each time and
requalification after each base change. Aggregate integration must then qualify
against current main before a separately approved final landing. The current
main retirement adapter checks ancestry against `origin/main`; preserve its hold
after integration merges or squash. Branch retirement, issue closure and local
cleanup remain separate, unauthorized operations in this task.

## External references

- [GitHub workflow execution and event refs](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows)
- [Manual workflow dispatch requirements](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)
- [GitHub Actions secure-use guidance](https://docs.github.com/en/actions/reference/security/secure-use)
- [CUE v0.18.0 release](https://github.com/cue-lang/cue/releases/tag/v0.18.0)
- [OTLP trace encoding](https://opentelemetry.io/docs/specs/otlp/)
