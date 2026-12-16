# Pinnacle desktop control and language boundaries

**proposed · revision 2 · arch-wayland-pinnacle**

[Umbrella #1](https://github.com/fatb4f/pinnacle-desktop/issues/1) · [Proposal #2](https://github.com/fatb4f/pinnacle-desktop/issues/2) · [Starting snapshot](https://github.com/fatb4f/pinnacle-desktop/tree/131fa08c7d4d650d1d1b4242ff709383e19c95a4)

One Arch Linux Wayland desktop. This proposal specifies a migration. It installs no controller, changes no bindings and activates no service.

## Why change the architecture?

Maintaining separate action tables and conversion rules across languages risks inconsistent desktop behavior. The current telemetry extension also ties Python packaging to native builds.

Define each desktop operation once, make Rust responsible for checking and applying it, and let Python administer the session independently. The first reference example is directional focus on the current output.

The repository snapshot targets Pinnacle 0.2.4 and launches generated/desktop.lua. Its signal and notification consumers use the PyO3 extension built with Maturin. The Rust registration adapter is a probe. No Rust controller is installed by that configuration.

## Decisions and alternatives

### Deterministic projection

Evaluate typed CUE functions during generation and testing. Enumerate finite domains and project exhaustive Rust matches with independent expected fixtures. A single mapping can produce the action registry, allowed IDs and conversion tests. The controller has no per-event dependency on a CUE evaluator.

CUE functions are experimental. Pin the evaluator and check external implementations separately. A CUE signature cannot prove Rust or Scheme behavior.

### Shared representation

Use Rust domain types as the common runtime model. Serde handles data encoding, zvariant supplies D-Bus signatures and checked adapters enforce narrower semantic types. A valid string on the wire can still be an unknown or unauthorized action. Keep domain validation separate from decoding.

Each projection needs parity tests. Untagged JSON would lose Scheme distinctions and cannot carry a live procedure.

### Process boundary

Move the single config owner to Rust and expose a narrow user-bus interface to Python. Keep Pinnacle's native Unix gRPC connection inside the controller. Python can restart independently and consume generated introspection data. The process boundary removes the need for a Python extension in the proposed control path.

IPC adds serialization and failure modes. The user bus alone does not isolate same-user processes. Recheck caller and session authority in Rust.

### Programmable policy

Start with finite rules. Introduce a Rust-hosted Steel worker only for stateful behavior that static tables cannot express conveniently. Scheme can propose an action from a snapshot while the controller retains mutation authority.

A worker shares process failures. A separate process costs IPC but permits isolation and restart. A Python-hosted VM suits experiments and couples policy availability to Python.

### Native Python packaging

Defer PyO3 until a measured workload requires in-process Rust and Python. Evaluate Maturin separately if an extension or executable must ship in a wheel. Cargo can build the controller and Python can use typed IPC without a shared interpreter ABI.

Existing signal and notification consumers still need their native telemetry path until replacement and rollback are qualified.

## Planned generation targets

| Target | Artifacts |
| --- | --- |
| Rust | Serde enums, exhaustive matches, checked adapters |
| Python | Pydantic models, an asynchronous client, typing stubs |
| Services | D-Bus introspection XML, systemd user units, OpenTelemetry configuration |
| Optional Steel | predicates, procedure wrappers |

The proposed baseline requires neither Steel nor a native Python extension. The target uses CUE v0.18.0 with the functions experiment. The Rust controller builds with Cargo and uses Tokio and zbus. Python uses uv, asyncio and dbus-fast. Native reload and quit remain available independently of the policy worker.

## Ownership and data flow

| Component | Authority |
| --- | --- |
| cue | Desired state, admissible values and reference projections |
| rust | Sole configuration client, authorization, queue and mutation attempts |
| pinnacle | Actual window state, native recovery and observed focus |
| python | Administration, service health and typed requests |
| systemd | User service lifecycle |
| otel | Loss-tolerant observation with no control authority |
| steel | Optional decision proposals with no compositor authority |

| Phase | Direction | Interface | Contents |
| --- | --- | --- | --- |
| build | cue → rust | code generation | Domain types, checked conversions and finite action tables |
| build | cue → python | code generation | D-Bus introspection XML, client models and test vectors |
| build | cue → systemd | projection | User service definitions without a duplicate Pinnacle config |
| runtime | python → systemd | user bus | Service state queries |
| runtime | python → rust | org.host.Desktop | Status, bindings or an action ID |
| runtime | rust → python | org.host.Desktop | Replies and completion signals correlated by ticket |
| runtime | rust → pinnacle | grpc-unix | Validated focus request |
| runtime | pinnacle → rust | grpc-unix | Signals and readback of actual focus |
| runtime | rust → otel | otlp-grpc | Bounded, redacted observations |
| deferred | rust → steel | IntoSteelVal | Snapshot with epoch and eligible action IDs |
| deferred | steel → rust | FromSteelVal | One candidate action or abstention |

## First operation — directional focus

The proposed user bus service org.host.Desktop at /org/host/Desktop exposes three methods. This is a Host interface. Pinnacle retains its own native API.

| Method | Input signature | Output signature |
| --- | --- | --- |
| GetStatus |  | tsssb |
| ListBindings |  | a(ssss) |
| DispatchAction | s | t |

GetStatus reports epoch, phase, requested_layer, confirmed_layer, observation_fresh. ListBindings returns rows of id, layer, group, description. Listing a binding grants no right to dispatch it. Shell commands and arbitrary evaluation are excluded.

| Direction | Allowed wire ID | Native action |
| --- | --- | --- |
| Left | focus_left | FocusLeft |
| Right | focus_right | FocusRight |
| Up | focus_up | FocusUp |
| Down | focus_down | FocusDown |

For example, a simulated request for focus_left maps to FocusLeft. With a fresh, authorized snapshot and a valid target, the admission decision is **enqueue**. A stale epoch yields **deny**. A cross-output target yields **noop**.

**Current dispatch gate — deny.** Live dispatch requires qualified lock observation. Simulations supply hypothetical observations. The caller supplies only action_id. Rust supplies all trusted facts. The first failed check determines the result. If every check passes, enqueue one request.

1. Rust verifies caller and session authorization. Failure returns **deny**.
2. The controller is ready. Failure returns **deny**.
3. An independent observation confirms unlock. Unknown fails closed. Failure returns **deny**.
4. The observation is fresh. Failure returns **deny**.
5. The observed epoch equals the controller epoch. Failure returns **deny**.
6. The action ID belongs to the generated allowlist. Failure returns **deny**.
7. An eligible target still exists. Failure returns **noop**.
8. The target is on the current output. Failure returns **noop**.
9. The bounded queue has space at admission. Failure returns **busy**.

Only enqueue returns a ticket. A pre-admission rejection has no ticket. ActionCompleted carries ticket, action_id, outcome with signature tss. Terminal outcomes are applied, noop, denied, failed, uncertain.

- Before applying a queued action, recheck authority, phase, unlock, freshness, epoch, ID and target. Queue capacity applies only at admission.
- Return denied if authority or state changed, or noop if the eligible target disappeared. Never substitute a different action.
- Apply at most one focus change through Pinnacle. Read back focus before reporting applied. A definite error is failed.
- If the outcome is uncertain, enter degraded, discard stale observations and reconcile in a new epoch without replay.
- Report the terminal outcome with the original ticket and action ID. Observations cannot trigger a repeat action.

### Controller lifecycle

| From | Event | To |
| --- | --- | --- |
| disconnected | connect | connecting |
| connecting | connected | registering |
| connecting | failure | degraded |
| connecting | stop | stopping |
| registering | verified | ready |
| registering | failure | degraded |
| registering | stop | stopping |
| ready | uncertain | degraded |
| ready | failure | degraded |
| ready | stop | stopping |
| degraded | newEpoch | connecting |
| degraded | stop | stopping |
| stopping | stopped | disconnected |

Telemetry uses otlp-grpc at 127.0.0.1:4317. Drop and count excess events. Keep only action_id, result, layer, duration_ms. Exclude titles and app IDs. Telemetry never triggers an action.

## Deferred policy runtime

Return exactly one eligible action ID or abstain. Rust checks the snapshot epoch and current eligibility again before dispatch. A deterministic policy must match the reference result. An adaptive policy may choose any currently admissible action. Load and test a candidate separately, then swap atomically. Retain the last good policy on failure. Use a thread-affine worker and reject reentrant calls. Keep the VM off the input path. Isolate or disable evaluation if hard resource limits cannot be enforced.

Use IntoSteelVal and FromSteelVal for values and RegisterFn to register Rust procedures. Distinguish symbols from strings, lists from vectors, void from null and exact from inexact numbers. Copy supported values. Reject cycles, non-finite numbers, wire overflow and unsupported values. Limit depth to 64 and total elements to 100000. Check handle owner and generation inside the VM. Never send handles over D-Bus. Consider a custom Serde backend only if repeated nested record conversions justify the extra mapping rules.

## Migration and rollback

1. Replace the native telemetry calls in the signal and notification consumers.
2. Compare redaction, error, backpressure and shutdown behavior.
3. Verify telemetry delivery, native recovery and focus readback in a nested session.
4. Reconcile the pinned API and descriptors with the selected upstream revision.

Keep one compositor configuration owner during cutover. Restore the previous launch and telemetry path if recovery, observed focus or telemetry regresses. **Ready to remove the existing extension — false.**

## Verification

The synthetic reference covers 4 mappings, 16 admission cases and 4 policy cases. These checks establish expected results only.

- [ ] Compare Rust and Python projections with the reference and check for generated drift.
- [ ] Round-trip the Serde models and D-Bus messages against the declared signatures.
- [ ] Reject narrowing conversions, unrecognized IDs and requests with untrusted authority fields.
- [ ] Check caller, epoch and verified unlock again at execution.
- [ ] Read back focus and test ambiguous results without replay.
- [ ] Exercise native recovery and rollback inside a nested session.

If Steel is enabled

- [ ] Round-trip supported Scheme types without erasing their distinctions.
- [ ] Reject cycles and stale handles and verify execution limits.
- [ ] Inject reload failures and confirm the last working policy survives.

## Reproduce this document

From the architecture directory with the pinned CUE version, run

    cue vet -c .
    cue export . -e architecture
    cue export . -e proposal --out text > README.md
    python3 verify.py

The verifier also renders the exported JSON in isolation and checks the result against this file.

[CUE functions](https://github.com/cue-lang/cue/discussions/4484) · [Serde data model](https://serde.rs/data-model.html) · [Steel runtime values](https://docs.rs/steel-core/latest/steel/rvals/)
