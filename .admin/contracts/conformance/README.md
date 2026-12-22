# Pinnacle decoder conformance

[Architecture #1](https://github.com/fatb4f/pinnacle-desktop/issues/1) →
[proposal #67](https://github.com/fatb4f/pinnacle-desktop/issues/67) →
[milestone 9](https://github.com/fatb4f/pinnacle-desktop/milestone/9).
The [implementation plan](../implementation/conformance/main.cue) assigns the
five fragments. The [template](../template/README.md) projects
[the registry](modules/architecture.cue) into [main.cue](main.cue).

**Decision under review.** Adopt CUE for constraints, reference functions,
faults and evidence evaluation. Keep the runtime in Rust. Begin with one
isolated decoder so a failed observation can be attributed to a specific
boundary. A synthetic pass leaves promotion on hold.

## From a contract to a verdict

```mermaid
flowchart TB
    Source["Pinned Pinnacle source, client API, descriptors and binary"] --> C["Compatibility and codec"]
    C --> S["Independent semantic rule"]
    S --> O["Operation and effect budget"]
    C --> A["Typed mutation at the upper limit"]
    A --> P["Valid control"]
    A --> N["Overflow probe"]
    P --> H["Independent Cargo binary · decoder_probe"]
    N --> H
    H --> J["signal-contract · internal JSON via Serde"]
    Maturin["Maturin · extension build only"] --> Ext["Existing PyO3 desktop adapter"]
    Ext -. Shares decoder .-> J
    H -.-> K["Separate ProtoJSON, protobuf and D-Bus suites"]
    H --> T["Rust OTel logs → private Collector → file"]
    H --> R["Decoded value, reason and calibrated counter on stdout"]
    T --> B["Independent readback and Python integer oracle"]
    R --> B
    I["Reviewed candidate, artifact and attempt"] --> B
    B --> V["CUE evaluator"]
    O --> V
    V --> OK["Pass"]
    V --> F["Confirmed discrepancy"]
    V --> G["Inconclusive"]
    G --> X["Repair observation gap and collect again"]
    X --> H
    F --> M["Minimize and replay with the control"]
    M --> A
    OK --> Q["Separate CI evidence gate"]
```

The native pair uses synthetic inputs and real Rust decoding, dispatch
instrumentation and OTLP transport. The offline suite supplies its own
synthetic observations. Authenticated release qualification, integrated
desktop effects and the automatic replay loop remain separate.

## Semantic derivation

Apply the [Python stack](https://github.com/fatb4f/factory/tree/785e839d15019b56ba85b391d756aa2a458b865d/python-stack)
processing order and [Python task deconstruction](https://github.com/fatb4f/python/blob/50a779d802fe25f1da410ff03dfdfd31d6788be9/docs/semantics/task-deconstruction.md).
The local contracts own Pinnacle semantics.

| Question | Constrained answer | Owner |
| --- | --- | --- |
| What data crosses which boundary? | A focus event enters the internal Serde decoder at one pinned revision and attempt. Its JSON contains `kind` and `window_id`. | [#68](modules/compatibility.cue) |
| What invariant defines success? | Accept integers in the closed interval from 0 to 4294967295. Identify a range rejection outside it. | [#69](modules/semantics.cue) |
| Which operation and policy apply? | Isolated decoding permits zero dispatches even on success. An integrated success would emit an event. | [#70](modules/operations.cue) |
| How do we compose a falsifiable case? | Fix the valid field and codec. Increment only the exact limit. Keep 4294967296 encoded until decode because a Rust `u32` cannot hold it. | [#71](modules/adversarial.cue) |
| Which state justifies a result? | Match both observations to the planned input bytes, role, candidate, dependency closure, run, attempt and clock. Pin one distinct correlation per role before execution. | [#72](modules/evidence.cue) |

Constrain the instance before projecting types. Python or xonsh orchestrates
the adapter, captures a normalized JSON review, validates it and invokes
`#Evaluate`. Use the pinned CUE master build and CPython for native evidence.
The shared module's v0.18 language floor preserves the separate #55 projector.
The Python checker authors its own expected outcomes.
For larger state spaces use Hypothesis to shrink transitions and replay seeds,
and Rust proptest for differential checks against independent fixtures.
Preserve the changed property and the valid counterpart while minimizing.

The [source schema](../../../src/cue/policy.cue) and
[Rust projection](../../../src/cue/render.cue) require `window_id`.
Canonical ProtoJSON `windowId` belongs to a separate pbjson suite. The
[protobuf stream](../../../src/proto/pinnacle/signal/v1/signal.proto)
carries a response field numbered 1 through prost and tonic. Test wire
malformation against that boundary separately. Use zbus and zvariant for
allowlisted D-Bus operations. A JSON result cannot qualify those transports.

## Evidence and failure handling

An independent observer must authenticate the target, bytes, effects, clock
and channel assessments. CUE compares supplied data and cannot attest its
origin. Use seconds for `start`, `at` and `now`. Reject observations outside
the attempt or older than 300 seconds. Missing required identities or
malformed input invalidate the review and require a hold. Keep raw observations
private. The exported `requirements` inventory describes evidence by stage.

Both focus fields must be present in the incoming JSON. The public contract
shares the application's field constraints and requires an explicit kind.
The paired control supplies that kind itself. Reject a null Git ID or a zero
digest even when both observations repeat the target exactly. The observer
must still resolve the Git objects and independently measure the digests.

| Observation | Behavior | Overall verdict |
| --- | --- | --- |
| Accept the control, reject the probe for range, measure zero effects and verify all channels | pass | pass |
| Reject both, accept overflow or report a confirmed different reason | fail | fail |
| Observe a prohibited dispatch with decoding or detector unavailable | fail | fail |
| Lose a counter or the specific rejection reason | inconclusive | inconclusive |
| Swap bytes, mix executions, duplicate a correlation or replay stale evidence | inconclusive | inconclusive |
| Establish correct behavior but lose a required channel | pass | inconclusive |
| Establish correct behavior and a confirmed channel failure | pass | fail for the channel |

A mismatched pair cannot establish a product defect. A single authenticated
observation can prove a prohibited effect after an interruption. It cannot
establish a pass. Keep instrumentation,
transport and detector results distinct. Coordinate with
[testing #44](../testing/modules/findings.cue) before adopting the rule for
confirmed effects when a detector is unavailable. Retain #47's separate
qualification policy. The [native entry point](../../../crates/desktop-native/src/lib.rs)
preserves the public `invalid signal` exception. The probe observes the shared
[Rust decoder](../../../crates/signal-contract/src/decoder.rs) before that mapping.
Only a Serde data rejection that succeeds with the same signal shape and a
wider integer outside `u32` establishes `integer-out-of-range`.

Cache only immutable inputs under a digest of their complete dependency
closure, including source, extractor, descriptor, generator, adapter and
toolchain. A descriptor change invalidates affected descendants. Unrelated
immutable inputs can be reused after digest verification. Always collect fresh
qualification evidence for the exact head, base, tree, contract, artifact and
attempt. The [template gate](../template/modules/promotion.cue) and CI owner
retain the evidence decision. No verdict grants dispatch, merge or cleanup.

## Native pair and private OTLP capture

Use a clean, locked test checkout at the independently reviewed head and
base. The [execution pins](modules/compatibility.cue) select CPython 3.15.3,
Linux amd64 CUE master `8617a06d5b458f502f741ea9a7d8afd1f91e7a3e`
(language v0.19.0) and the Collector Contrib 0.153.0 binary. Verify the
archive and binary hashes before use. To reproduce CUE, extract the
[source archive](https://codeload.github.com/cue-lang/cue/tar.gz/8617a06d5b458f502f741ea9a7d8afd1f91e7a3e)
and use Go 1.27.4 with `CGO_ENABLED=0 GOEXPERIMENT=nodwarf5 go build
-trimpath -mod=readonly -buildvcs=false -o ../cue ./cmd/cue`.

The [probe](probe/Cargo.toml) has a separate lockfile and depends directly
on `signal-contract`. The [private build contract](modules/operations.cue)
pins its lock digest. Keep the desktop extension's PyO3 and Maturin build
independent. Both clients call the same decoder. Only the probe runs here.

Put that `cue`, Rust/Cargo 1.95.0, the system C toolchain and GNU `readelf`
on `PATH`. Set `PY` and `OTELCOL` to the Python and Collector executables.
Set `CANDIDATE` and `BASE` from the PR handoff. Preload the locked Rust
dependencies for offline use. Always keep Cargo targets outside the checkout.

```bash
set -euo pipefail
export CUE_REGISTRY=none
private=$(mktemp -d)
manifest=.admin/contracts/conformance/probe/Cargo.toml
cargo tree --manifest-path "$manifest" --locked --offline
cargo test --manifest-path "$manifest" --locked --offline --target-dir "$private/tests"
"$PY" -IB .admin/contracts/conformance/native.py \
  --head "$CANDIDATE" --base "$BASE" --collector "$OTELCOL" --out "$private/pair"
"$PY" -IB .admin/contracts/conformance/test_native.py "$private/pair"
```

The observer builds the binary in a new temporary target with a restricted
tool path that excludes Python and Maturin. Rust maps checkout and Cargo
home paths to stable prefixes in compiled diagnostics. Cargo also uses
the absolute path of the local decoder dependency in its build identity.
For the #55 comparison, expose the combined tree read-only at the same
logical checkout path in a private mount namespace. Use a fresh target
and require identical binary and dependency graph digests.
The observer checks the lockfile and
resolved Linux graph for extension dependencies and inspects ELF dynamic
libraries and imports for Python linkage. The private `build.json` records
manifest and lockfile digests, package versions, features and dependency
edges. The closure binds this record to the pair. Auditing it requires
the same locked sources and offline Cargo metadata.

The observer measures the Git tree, last decoder source revision, local
`generated/wire.pb`, contract inventory, toolchain and compiled probe. It
derives a fresh correlation from the invocation, role and exact input bytes.
Each case runs against its own temporary loopback Collector and file exporter.
The probe receives only the port, correlation and raw input. Never send
desktop traffic to this test listener.

The SDK counts `desktop.pinnacle` emissions synchronously. Real calibration
events 1 and 2 bracket the measured interval on that same logger. A zero
requires the counter to read 1 both before and after decode and the Collector
to receive both calibration events with nothing between them. The separate
`decoder.observe` record must agree with stdout, including the decoded
value or null, rejection reason and counter readings. Both reports originate
in one decoder. The observer checks the bytes, clock, delivered events and
integer semantics separately. A wrong decoder result and a disagreement
between the detector and CUE are distinct failures.

Keep `plan.json`, per-case readbacks, raw logs, hashes, `review.json` and
`verdict.json` outside Git. A capture error, partial directory or nonzero exit
requires a hold. Auditing a saved capture preserves its original clock and
cannot renew eligibility. This experiment grants no desktop or release authority.

## Coverage against the integration proposal

Reviewed [#54 at 43c98b8](https://github.com/fatb4f/pinnacle-desktop/tree/43c98b83506cd9f01d7a42ca4db27ac45c5d20a0).
The earlier worker candidate `e28f8ed` descends from #23 on an older base.
Preserve that ancestry during separate reconciliation. This proposal carries
its requirements forward without claiming that its installer has landed.

| Concern | Owner and current gap |
| --- | --- |
| Host inventory, installation and `$start` | [#23](../implementation/ci/asset-cache.cue) owns digests, manifests, offline activation, dependency replay and rejection of corrupt inputs, substituted executables and missing dependencies. The earlier candidate paired xonsh 0.25.0 with Python 3.15.3 and rust-script 0.36.0 with Rust 1.94.0 and itoa 1.0.15. Verify both in addition to stable CUE, CUE master, Python, Rust and Pinnacle. An inventory omission leaves installation unknown. |
| Worker environments | [#58 and #59](../implementation/codex/domains.cue) already bind [five domains](../codex/modules/domains.cue). Reconcile the earlier `codex/workers` uv 0.13.9 workspace with that authority. Generate one profile per member. Remote workers need `remote.json`, `locale-host` needs terminal Git and worktree instructions, and both Desktop profiles need Git, worktree and local environment previews. Android inherits only `remote-cloud` or `remote-host`. Actual remote and device qualification remains open. |
| Handoffs and integration | [#63–#65](../codex/README.md) cover claims, attribution and evidence. Keep #66 deferred. [#9](https://github.com/fatb4f/pinnacle-desktop/issues/9), [#52 and #53](../worktrees/README.md) own sequencing, worktrees and retirement. Test each pinned fragment in a locked test checkout, review dependencies and preserve ancestry into integration. Recheck the combined tree before any approved landing or retirement. |
| Source compatibility | [The upstream review](../architecture/pinnacle.cue) records `12d0241`. The earlier asset candidate pins `c41cae1` for v0.2.4. Require a matched binary, descriptor and client before claiming compatibility. |
| Host CI | [#22](../implementation/ci/qualification.cue) consumes [six new requests](../ci/profiles/conformance.cue) alongside the existing 47 once #55 is present. #57 and #56 still own the staged asset changes. A profile request, cache hit or build cannot establish live behavior. |

## Reproduce from the repository root

```sh
cue vet -c ./.admin/contracts/conformance/...
python3 -IB .admin/contracts/conformance/check.py
cue export ./.admin/contracts/conformance -e pair
python3 -IB .admin/contracts/implementation/verify.py
```

Use `check.py --write` after changing the registry. To compare compilers, run
the same checks with the pinned development executable first on `PATH` as
`cue`. Compare `check.py --report` output for all 40 synthetic reviews.
Both modes also run the private `_counterexamples` from the adversarial
module. The runner checks its own expected inventory and outcomes before
emitting the report. Run without `--report` for the separate counts.

- Challenge all nine identity fields with zero, missing and malformed
  values, then zero them together. Check both `#Review` and `#Evaluate`.
- Compare seven event inputs against the application, focus and exact-limit
  schemas. Only the application admits a different known signal kind.
- Replay 15 assignment and 34 destination cases against a synthetic graph
  built from the six implementation declarations. No network is required.

For a read-only GitHub comparison run
`python3 -IB .admin/contracts/implementation/check_issues.py --topic conformance`.
Add `--current-thread` only in the originating session. The marker is a SHA-256
digest of its identifier. Keep the raw identifier and discussion private.
