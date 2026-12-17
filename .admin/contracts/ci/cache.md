# CI asset cache

The [asset plan](assets/assets.cue) pins Linux x86-64 inputs for the
[advisory build](../../../.github/workflows/contract-assets.yml). Keep the cache
and each fresh output directory outside the checkout.

Export the runner inventory from the repository root with
`cue export .admin/contracts/ci/assets/assets.cue -e runnerAssets`.
The four `fetch` entries store archives. Only `edgeBinary` is compiled into
the input cache. The `replay` map identifies files to rehash after extraction.
The workflow saves only after offline replay with `--exact-store`, which
rejects extra entries and rechecks all five objects without deleting anything.
Use a dedicated store for this mode. The `freshBuild` and `nestedCache`
sections describe the separate producer and consumer of the compositor.

| Object | Checks before use |
| --- | --- |
| CUE v0.18.0 release | Archive and executable SHA-256, version, bootstrap equality with the exported plan |
| CUE master snapshot | Immutable commit, source archive SHA-256 and go.sum digest |
| Snapshot compiler | Go 1.27.4, trimmed paths, disabled cgo and VCS metadata, expected executable digest |
| OTel Collector Contrib v0.153.0 | Release archive and executable SHA-256 |
| Pinnacle v0.2.4 | Commit, source archive SHA-256, workspace version and Cargo.lock digest |

Run from the repository root with Python 3.12+, curl and Go 1.27.4 on PATH.
The first run fetches missing archives and Go modules, then compiles the snapshot.
The second invocation verifies the same objects without downloads or compilation.

```sh
work=$(mktemp -d)
python3 -IB .admin/contracts/ci/test_cache.py
python3 -IB .admin/contracts/ci/cache.py --cache "$work/store" --out "$work/tools"
python3 -IB .admin/contracts/ci/cache.py --cache "$work/store" --out "$work/replay" --offline
"$work/tools/cue" vet -c .admin/contracts/ci/assets/assets.cue
```

CUE v0.18.0 remains the policy compiler. The pinned master snapshot checks
compatibility independently. Updating a pin requires reviewing the new source
and measuring the matching executable outside the cache. Update the small
Python bootstrap copy for stable CUE changes. A missing or altered object fails
offline. Online, only a verified replacement is installed.

GitHub restores an exact key over the plan and adapter. Only pushes save the
verified input store. Pull requests run without write permissions and never
publish cache entries through this workflow. Keep untrusted artifacts away
from privileged jobs. A corrupt immutable hosted entry requires cache eviction
or a key version bump.

## Pinnacle executable for nested tests

| Trigger | Compilation | Executable cache |
| --- | --- | --- |
| Push | Always fresh | Save on miss, isolate local output, restore and verify |
| Pull request | Input checks only | No publication or executable use |
| Manual, no pin | Always fresh | No publication or restore |
| Manual, trusted `nested_pin` | Skipped | Exact restore only, no compilation credit |

A fresh build verifies the source and lock, selects Rust 1.94.0 and the dev
profile, disables default features and incremental compilation, and uses a
new Cargo target directory. The adapter runs `cargo fetch --locked` followed
by `cargo build --frozen`. It requires one newly compiled Pinnacle binary in
Cargo's JSON, then checks its digest, version, profile and compiler.

The nested store holds **only** `pinnacle`. Its key uses the recipe SHA-256
and executable SHA-256. The recipe binds the source revision and archive,
lock, target, profile, flags, Rust and Cargo versions, platform, runner image,
native package inventory digest and adapter. Changes invalidate reuse.

The push job passes the measured pin directly to the restore step. For a
later nested-only run, take `pin` from `pinnacle-build.json` in the metadata
artifact of an independently approved, successful push. Verify the origin,
branch and run first. Supply that value as `nested_pin` when the workflow is
available for manual dispatch. The input is a trust decision, not a signature.
Never take a pin from the cache. The entry must be visible to this ref.

The adapter remeasures the recipe, rejects non-exact matches, links and extra
files, then verifies both the restored bytes and a new copy before running
`--version`. An absent, corrupt or incompatible entry stops the consumer.
A verified copy is available to later steps in the same job through
`PINNACLE_NESTED_EXE`. The workflow exercises the handoff without launching
a desktop.

## Evidence boundary

`nested-input.json` is a per-run diagnostic. Its CUE schema requires the
current run and attempt, `pending` evidence and a `hold` decision. No Cargo
target, receipt, span or verdict enters either cache. The cache never satisfies
a compilation check or a nested observation.

For an actual nested test, bind a fresh #55 invocation to the candidate,
base, tree, contract, measured artifact, toolchain, run and attempt. Check
descriptor compatibility before launch. Require independent, fresh OTel
observations for every assigned check, including executable integrity,
backend window, window lifecycle and Collector drain. A rerun must acquire
new evidence even when the executable bytes are unchanged.
