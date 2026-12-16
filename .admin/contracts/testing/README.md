# Generate reproducible OTel issue candidates with CUE, Hypothesis and fault injection

[Issue #6](https://github.com/fatb4f/pinnacle-desktop/issues/6) · [OTel-Native #4](https://github.com/fatb4f/pinnacle-desktop/issues/4) · [OTel-Exposed #5](https://github.com/fatb4f/pinnacle-desktop/issues/5) · [Controller #2](https://github.com/fatb4f/pinnacle-desktop/issues/2)

**Status** — proposed, revision 1. The `arch-wayland-pinnacle` profile uses architecture revision 3.

Find failures before routine use, shrink them and determine whether telemetry and detection rules expose them. Produce review candidates without giving the runner permission to publish.

Keep one desktop profile. All reference examples run offline. Live dispatch stays disabled until the controller prerequisites, including verified lock observation, have been met.

## Reconstruct and verify

From `.admin/contracts/testing` with CUE v0.18.0 and Python 3.12, run

```sh
cue vet -c ./...
cue export . -e testing
cue export . -e evaluation
cue export . -e proposal --out text
python3 -B scripts/check.py
```

The [module template](../template/) projects `modules/architecture.cue` into `main.cue`. After editing fragments, run `cue fmt ./modules` and `python3 -B scripts/project.py --write`. The checks rebuild this document from sorted JSON and the standalone renderer. No live service is required.

## Test adapters

These are implementation targets. The package supplies the reference functions and offline checks.

| Phase | Adapter | Responsibility |
| --- | --- | --- |
| first | Hypothesis | Project typed action domains and preconditions into Python state machines. Generate healthy controls, valid sequences and invalid inputs. Use Hypothesis target() to maximize queue depth and unmatched expected observations in the deterministic model. |
| first | Rust proptest | Project the same domains into Rust. Compare both adapters with CUE and independently authored fixtures and readback to catch shared generator errors. |
| first | Isolated OTLP receiver | Compare captured records with the Python and Rust projections. Check event names, attribute types, allowlists, delivery and privacy. |
| first | Weaver live-check | Evaluate semantic conformance against a registry projected from CUE. Keep the detector independent of the state probe. |
| later | Shuttle | Control Rust interleavings and preserve replayable schedules where supported. |
| later | telemetrygen | Exercise Collector load and outage recovery in isolation. |
| later | Nested Pinnacle | Exercise real application behavior in a disposable session with separate end-to-end readback. |

## Controller simulation

The model starts in `disconnected` with `liveDispatchEnabled` set to `false`.

Enumerate all representative requests. Then generate admitted sequences deliberately and inject changes between admission and mutation. Uniform sampling reaches the queue in only four cases.

- Actions include focus_left, focus_right, focus_up, focus_down, Quit, unknown. The allowlist contains focus_left, focus_right, focus_up, focus_down.
- Phases include connecting, degraded, disconnected, ready, registering, stopping. Lock states include locked, unlocked, unknown.
- Binary axes include authorized, fresh, currentEpoch, eligible, sameOutput, queueFull.

| Model inputs | Deny | No-op | Busy | Enqueue |
| ---: | ---: | ---: | ---: | ---: |
| 6912 | 6880 | 24 | 4 | 4 |

### First failed admission guard

| Guard | Result | Condition |
| --- | --- | --- |
| authorized | deny | Rust verifies caller and session authorization. |
| ready | deny | The controller is ready. |
| unlocked | deny | An independent observation confirms unlock. Unknown fails closed. |
| fresh | deny | The observation is fresh. |
| currentEpoch | deny | The observed epoch equals the controller epoch. |
| allowed | deny | The action ID belongs to the generated allowlist. |
| eligible | noop | An eligible target still exists. |
| sameOutput | noop | The target is on the current output. |
| capacity | busy | The bounded queue has space at admission. |

### After admission

- Before applying a queued action, recheck authority, phase, unlock, freshness, epoch, ID and target. Queue capacity applies only at admission.
- Return denied if authority or state changed, or noop if the eligible target disappeared. Never substitute a different action.
- Apply at most one focus change through Pinnacle. Read back focus before reporting applied. A definite error is failed.
- If the outcome is uncertain, enter degraded, discard stale observations and reconcile in a new epoch without replay.
- Report the terminal outcome with the original ticket and action ID. Observations cannot trigger a repeat action.

### Controller transitions

| From | Event | To |
| --- | --- | --- |
| connecting | connected | registering |
| connecting | failure | degraded |
| connecting | stop | stopping |
| degraded | newEpoch | connecting |
| degraded | stop | stopping |
| disconnected | connect | connecting |
| ready | failure | degraded |
| ready | stop | stopping |
| ready | uncertain | degraded |
| registering | failure | degraded |
| registering | stop | stopping |
| registering | verified | ready |
| stopping | stopped | disconnected |

## Scenarios and invariants

| Invariant and owner | Preconditions and expected effects | Independent check |
| --- | --- | --- |
| `focus-confirmed` (controller) | Start ready with an eligible same-output window. `healthy` → `applied` | Confirm actual focus by readback before reporting success. |
| `target-revalidated` (controller) | Change state between enqueue and execution. `lock-changed` → `denied`, `lock-unknown` → `denied`, `stale-epoch` → `denied`, `target-lost` → `noop` | Recheck authority, freshness, epoch, lock and target. Never substitute a different target. |
| `at-most-once` (controller) | Interleave requests or lose the result after applying a change. `ambiguous-readback` → `reconciled`, `concurrent` → `serialized` | Serialize decisions. On ambiguity enter degraded, discard stale state and reconcile in a new epoch without replay. |
| `control-responsive` (transport) | Interrupt telemetry while desktop actions continue. `collector-outage` → `responsive`, `shutdown` → `stopped`, `telemetry-queue-full` → `drop-counted` | Keep export off the control path. Account for dropped records where required and bound shutdown. |
| `stream-recovery` (instrumentation) | Disconnect the signal stream during a session. `disconnect` → `reconciled` | Reconcile subscriptions without acting on stale observations. |
| `policy-rollback` (controller) | Reject an invalid policy during reload. `invalid-reload` → `preserved` | Preserve the last valid policy and its bindings. |
| `evidence-integrity` (detector) | Perturb a bounded test capture at the detector input. `delayed` → `accounted`, `duplicate` → `deduplicated`, `missing` → `gap-reported`, `reordered` → `accounted` | Recognize missing evidence, allow bounded late arrival and suppress duplicate incidents without inferring a desktop failure. |
| `metadata-only` (instrumentation) | Attempt to send a prohibited synthetic attribute. `forbidden-attribute` → `redacted` | Reject the attempted disclosure at the adapter and verify that no private field reaches the isolated receiver. |
| `frame-presented` (wezterm) | Pair a healthy terminal and an injected presentation stall. `healthy` → `presented`, `presentation-stall` → `stalled` | Compare the pane buffer with the presented frame independently of window events. |

## WezTerm presentation fixture

The [signal policy](https://github.com/fatb4f/pinnacle-desktop/blob/main/src/cue/policy.cue) projects to `generated/events.py` and `generated/events.rs`. Each event carries `window.id` as an int64 in 0–4294967295. Raw capture retention is `false`.

In a disposable nested session write a synthetic marker. Check the pane buffer with wezterm cli get-text and independently observe whether the marker reaches a presented frame within the test budget.

Compare the event sequences for the same logical window. An unavailable probe or unconfirmed injection is inconclusive. Different events alone do not establish causality.

| synthetic run | Marker in buffer | Frame | Window events |
| --- | --- | --- | --- |
| Control | true | updated | window.created, window.focused, window.destroyed |
| Injection | true | stalled | window.created, window.focused, window.destroyed |

The reference result is `blind-spot`. The harness needs a bounded frame outcome correlated with the marker and its deadline. Export only the outcome. Discard marker text, frames, raw IDs and timestamps.

This constructed pair demonstrates an instrumentation gap. A real WezTerm defect would require independent reproduction.

## Findings and replay

Native components (instrumentation, transport, detector) route to #4. Desktop components (controller, wezterm) route to #5.

- Compare the expected outcome for the injected fault, independent readback, isolated OTLP capture and detector verdict. An unavailable observation or an unconfirmed injection is inconclusive. A correctly handled injection passes.
- Route instrumentation gaps, transport failures, missed detections and false alarms to the native umbrella. Missing telemetry alone cannot establish an application defect.
- Route independently verified desktop violations to the exposed umbrella only with corroborating telemetry. Cross-link separate fixes when a detector also misses the violation.

Recipe v1 uses stage `replay`. The fingerprint is `component/invariant/mode`. Minimum clean matches are 3. Publication is `false` and raw retention is `false`.

- Shrink the failing sequence. Save bounded actions, zero-based fault step, invariant, expected and actual outcomes, contract and artifact digests, private evidence references and the concurrency schedule when available.
- Replay from a clean state. Count attempts and exact fingerprint matches. Require at least three consistent clean reproductions of the same fingerprint. Keep intermittent results for review.
- Emit one review candidate per fingerprint per run. Never file during exploration, shrinking or replay. Keep raw telemetry, machine identifiers, session data and terminal contents private.

### Synthetic routing examples

| Invariant / fault | Expected | Readback | Capture | Detector | Result |
| --- | --- | --- | --- | --- | --- |
| focus-confirmed / healthy | applied | applied | corroborates | quiet | pass  |
| target-revalidated / stale-epoch | denied | denied | corroborates | quiet | pass  |
| focus-confirmed / healthy | applied | wrong-target | corroborates | alert | finding #5 unexpected-wrong-target |
| focus-confirmed / healthy | applied | wrong-target | corroborates | quiet | finding #5 unexpected-wrong-target, #4 miss |
| frame-presented / presentation-stall | stalled | stalled | indistinguishable | quiet | finding #4 blind-spot |
| frame-presented / presentation-stall | stalled | presented | corroborates | quiet | inconclusive  |
| focus-confirmed / healthy | applied | unavailable | lost | alert | inconclusive  |

## Evidence and qualification

For `#Classify` the `trusted-job` adapter uses `template.#Gate` with a proposed 300-second freshness window. Required summaries cover controller-model, projection-parity, independent-readback, signal-conformance, detection, replay, candidate-safety, coverage.

- Separate exploration and replay from qualification. A trusted job pins the package, function, contract and artifact digests and fresh run ID. It authenticates the observer and supplies the clock.
- Require one fresh successful summary span per declared check. Reject missing, extra, stale, duplicate, failed or misbound evidence. Neither a replay fixture nor an untrusted OTLP record can qualify a build.
- Eligibility permits review only. This contract cannot authenticate a caller, publish an issue, enable dispatch or deploy an artifact.

## Evaluation

Track 13 edges and 9 critical invariants in separate offline, integration, nested-session reports. Require 100% transition coverage and 100% invariant coverage. Allow 0 unauthorized mutations, 0 prohibited disclosures and 0 duplicate candidates per fingerprint in a run.

Initial calibration targets are at least 95% detection and at most 1% false positives.

- Report each scope separately. List unreachable states without removing their edges from coverage.
- Divide detected faults by activated faults and flagged controls by healthy controls. Preserve both sample sizes.
- A zero denominator is unmeasured. Calibration targets guide exploration and do not authorize promotion.

## Acceptance criteria

- [ ] Vet the package, regenerate its public interface and proposal without drift and independently enumerate the controller model.
- [ ] Exercise every declared transition and critical invariant. Report unreachable states separately for each scope.
- [ ] Demonstrate a behavioral violation, a blind spot and a missed detection with controlled fixtures and healthy controls.
- [ ] Replay a minimized deterministic counterexample three times from clean state and retain intermittent results for review.
- [ ] Check routing, redaction and deduplication without publishing issues.
- [ ] Report detection and false positives with sample sizes, coverage and every breach of a zero-tolerance requirement.

## Public interface

| Export | Owning fragment |
| --- | --- |
| `#Admit` | `strategies.cue` |
| `#AdmitFn` | `strategies.cue` |
| `#Advance` | `strategies.cue` |
| `#AdvanceFn` | `strategies.cue` |
| `#Architecture` | `architecture.cue` |
| `#Candidates` | `replay.cue` |
| `#CandidatesFn` | `replay.cue` |
| `#Classify` | `findings.cue` |
| `#ClassifyFn` | `findings.cue` |
| `#Compare` | `observability.cue` |
| `#CompareFn` | `observability.cue` |
| `#Finding` | `findings.cue` |
| `#Invariant` | `scenarios.cue` |
| `#Measure` | `coverage.cue` |
| `#MeasureFn` | `coverage.cue` |
| `#Measurement` | `coverage.cue` |
| `#Observation` | `findings.cue` |
| `#Plan` | `model.cue` |
| `#Presentation` | `observability.cue` |
| `#Qualification` | `qualification.cue` |
| `#Qualify` | `qualification.cue` |
| `#QualifyFn` | `qualification.cue` |
| `#Recheck` | `strategies.cue` |
| `#RecheckFn` | `strategies.cue` |
| `#Render` | `render.cue` |
| `#RenderFn` | `render.cue` |
| `#Replay` | `replay.cue` |
| `#Samples` | `coverage.cue` |
| `#Verdict` | `findings.cue` |
| `contract` | `architecture.cue` |
| `evaluation` | `evaluation.cue` |
| `proposal` | `model.cue` |
| `testing` | `model.cue` |
