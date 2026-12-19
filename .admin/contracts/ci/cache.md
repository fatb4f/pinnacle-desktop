# CI asset cache

The [asset plan](assets/assets.cue) pins Linux x86-64 inputs for the
[advisory build](../../../.github/workflows/contract-assets.yml). Keep the cache
and each fresh output directory outside the checkout.

Export the runner inventory from the repository root with
`cue export .admin/contracts/ci/assets/assets.cue -e runnerAssets`.
The five `fetch` entries store archives. Only `edgeBinary` is compiled into
the input cache. The `replay` map identifies files to rehash after extraction.
The workflow saves only after offline replay with `--exact-store`, which
rejects extra entries and rechecks all six objects without deleting anything.
Use a dedicated store for this mode. The `freshBuild` and `nestedCache`
sections describe the separate producer and consumer of the compositor.

| Object | Checks before use |
| --- | --- |
| CUE v0.18.0 release | Archive and executable SHA-256, version, bootstrap equality with the exported plan |
| CUE master snapshot | Immutable commit, source archive SHA-256 and go.sum digest |
| Snapshot compiler | Go 1.27.4, trimmed paths, disabled cgo and VCS metadata, expected executable digest |
| OTel Collector Contrib v0.153.0 | Release archive and executable SHA-256 |
| CPython 3.15.3 | Standalone Linux archive SHA-256, single regular interpreter member and isolated version probe |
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

## Downloadable Host tools

After fresh compilation and an exact executable restore, pushes to `main`
or `integration/desktop-ci` can publish a seven-day Actions artifact named
`host-tools-linux-amd64-<run>-<attempt>`. Pull requests, fragment pushes
and manual dispatches cannot publish this bundle. The separate
`pinnacle-inputs-*` artifact contains build diagnostics only.

The adapter compares the current checkout, plan, build recipe, fresh binary
and restored copy before staging these five files. It validates the manifest
against `#HostBundle` and binds the pin to the restored executable digest.

| File | Purpose |
| --- | --- |
| `cue` | Policy compiler v0.18.0 |
| `cue-edge` | Reviewed CUE master snapshot, available locally as `cue-master` |
| `pinnacle` | Dev build for nested tests on a compatible Linux host with native libraries |
| `python.tar.gz` | Relocatable CPython distribution including the standard library |
| `manifest.json` | Commit, run, attempt, platform, recipe-executable pin and four file digests |

The Python archive comes from the 20261215 python-build-standalone release.
Review the version, URL and archive digest together when adopting a newer
stable release. Keep the consumer's trusted pins in sync. Neither Python
nor the master snapshot floats during replay.

Choose an independently reviewed successful Contract assets push. Check
its branch, commit, run and attempt, then take the artifact ID and SHA-256
from that run's summary. Download the original ZIP before extracting it.

```sh
gh api "repos/fatb4f/pinnacle-desktop/actions/artifacts/$id/zip" > host-tools.zip
printf '%s  host-tools.zip\n' "$sha256" | sha256sum --check -
```

Verify the exact inventory, manifest identity, trusted tool pins and all
four hashes before executing anything. ZIP transfer loses executable modes.
Install in a private directory, restore executable bits on the three binaries
and unpack the Python distribution with a safe tar filter. Keep the nested
Pinnacle build separate from the login compositor. Check native library
compatibility with the Ubuntu 24.04 builder before using it on other
distributions. Do not alias incompatible shared library versions.
The bundle includes no
session configuration and grants no qualification credit.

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

## Paired decoder and validator

The [decoder asset plan](assets/assets.cue) for #23 consumes the reviewed
[probe lock and build constraints](../conformance/modules/operations.cue)
and [execution pins](../conformance/modules/compatibility.cue) from #67.
The Host bundle keeps its own CUE snapshot and Pinnacle toolchain.

| GitHub Actions store | Contents | Reuse |
| --- | --- | --- |
| `decoder-inputs-v1-linux-amd64-*` | CUE master source and executable plus each crates.io archive from the locked standalone probe | Verify every digest, reconstruct a private Cargo directory source and replay offline before saving on a push. |
| `pinnacle-decoder-v1-*` | `decoder_probe` and `validator.zip` | Match the producer's recipe and both payload digests exactly before execution. |

The paired build uses CUE language v0.19.0 at `c6a22c6c282d` with Go 1.27.5
and `GOEXPERIMENT=nodwarf5`. It reuses the verified CPython 3.15.3 archive
and Collector 0.153.0 from the six Host inputs. Rust 1.95.0 builds the probe
in a new target with the restricted tool path, dependency and ELF checks from
[the observer](../conformance/native.py). The validator ZIP contains
hash-based CPython bytecode for the offline checks and observer, their CUE
modules and the two support scripts, all with relative filenames.

On a matching push, the workflow builds first, saves the verified pair on
a miss, moves the producer aside and requires an exact Actions restore. The
step summary records the pin. The recipe includes the entire candidate tree,
both plans, adapter, toolchains and runner inventory. Any tree change requires
a new pin. Actions cache access is scoped to the ref and GitHub's permitted
fallback refs. A branch build does not populate the default branch's cache.
PRs can verify and replay the inputs. They cannot save or consume a cached
decoder executable. A nested-only dispatch skips this lane.

For an offline consumer, start with the six verified inputs staged in
`$RUNNER_TEMP/tools`, a clean checkout of the same tree and a compatible
runner. Restore the exact input store to `$RUNNER_TEMP/decoder-inputs` and the
payload store to `$RUNNER_TEMP/decoder-bin`. Set `PIN` from a separately
reviewed successful producer run. Never derive the expected pin from the cache.

```sh
adapter=.admin/contracts/ci/cache.py
python3 -IB "$adapter" decoder inputs --tools "$RUNNER_TEMP/tools" --offline
export PATH="$RUNNER_TEMP/decoder-tools:$PATH" RUSTUP_TOOLCHAIN=1.95.0
"$RUNNER_TEMP/decoder-tools/python/bin/python3.15" -IB "$adapter" decoder restore \
  --tools "$RUNNER_TEMP/tools" --pin "$PIN"
```

The consumer verifies the exact inventory and both copies, runs the
packaged synthetic suite and compares the two restored probe responses with
fresh loopback Collector records. It discards those records. The cache holds
no build target, Cargo configuration, telemetry, receipt or verdict. This
smoke test grants no qualification credit. Run the independent
[native campaign](../conformance/README.md) from fresh sources for evidence.
