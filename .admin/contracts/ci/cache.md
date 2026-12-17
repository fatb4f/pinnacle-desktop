# CI asset cache

The [asset plan](assets/assets.cue) pins Linux x86-64 inputs for the
[advisory build](../../../.github/workflows/contract-assets.yml). Keep the cache
and each fresh output directory outside the checkout.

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
or a key version bump. The separate Pinnacle compilation step runs on pushes
and manual dispatch, using locked fetch and frozen build. It excludes Snowcap
and records the binary digest. Compiled Pinnacle, Cargo target directories,
telemetry, qualification receipts and promotion decisions stay out of the
cache. The input manifest describes cache hits and verified hashes. It cannot
authorize a merge or establish runtime behavior.
