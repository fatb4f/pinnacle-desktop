# Pinnacle desktop control and language boundaries

**proposed · revision 3 · arch-wayland-pinnacle**

[Umbrella #1](https://github.com/fatb4f/pinnacle-desktop/issues/1) · [Proposal #2](https://github.com/fatb4f/pinnacle-desktop/issues/2) · [Starting snapshot](https://github.com/fatb4f/pinnacle-desktop/tree/131fa08c7d4d650d1d1b4242ff709383e19c95a4)

One Arch Linux Wayland desktop. This proposal specifies a migration. It installs no controller, changes no bindings and activates no service.

## Why change the architecture?

Maintaining separate action tables and conversion rules across languages risks inconsistent desktop behavior. The current telemetry extension also ties Python packaging to native builds.

Define each desktop operation once, make Rust responsible for checking and applying it, and let Python administer the session independently. The first reference example is directional focus on the current output.

The repository snapshot targets Pinnacle 0.2.4 and launches generated/desktop.lua. Its signal and notification consumers use the PyO3 extension built with Maturin. The Rust registration adapter is a probe. No Rust controller is installed by that configuration.

## Why Rust over Lua for Pinnacle?

Choose Rust for the persistent configuration client. Generated domain types, exhaustive state transitions, typed handles and Result-based errors make API migrations easier to check during compilation and testing.

Both clients run outside the compositor and use gRPC over a Unix socket. The choice concerns control and maintenance. No rendering or input-latency gain is assumed. Lua is simpler to edit and useful for standalone probes. Rust adds compilation and tooling overhead but provides compiler-assisted refactoring, Tokio, typed D-Bus integration, instrumentation and Cargo tests. Lua remains optional for probes and experimental scripts.

These scores are the original design estimates out of 10. No benchmark was run.

| Criterion | Rust | Lua |
| --- | --- | --- |
| Contract enforcement | 10 | 6 |
| Runtime orchestration | 9 | 6 |
| Observability | 9 | 5 |
| Rapid iteration | 6 | 10 |
| Deployment reproducibility | 9 | 7 |
| Implementation simplicity | 5 | 10 |

### Build and launch

Build ahead of time with Cargo.lock. Have Pinnacle run the compiled client from pinnacle.toml without invoking Cargo at login. Resolve the placeholder to the actual absolute executable path before use.

    run = ["<absolute-user-bin>/pinnacle-config"]

CUE projects generated/desktop.json. For compatible value changes, re-export and validate the manifest, then reload the client without recompiling. Rebuild and requalify when executable behavior, generated types, compiled identifier sets or API bindings change. Keep the last known good executable and its matching manifest together. Reject an incompatible pair before activation.

The following paths describe the proposed layout. Reuse existing modules where their roles coincide.

| Path | Role |
| --- | --- |
| src/cue/app.cue | Select the one desktop profile |
| src/cue/platform/pinnacle/ | Schema, domain policies and projections |
| crates/runtime/Cargo.toml | Build the proposed client |
| crates/runtime/src/main.rs | Bootstrap the client |
| crates/runtime/src/contract.rs | Decode and validate the manifest |
| crates/runtime/src/state.rs | Track epochs, mode and health separately |
| crates/runtime/src/reconcile.rs | Compare observations with intended changes |
| crates/runtime/src/adapters/ | Separate Pinnacle, D-Bus, systemd and telemetry integration |
| tests/ | Exercise invariants and adapter parity |

| Candidate crate | Role |
| --- | --- |
| pinnacle-api | Pinned compositor adapter |
| serde | Typed projections |
| serde_json | Validated JSON configuration boundary |
| tokio | Async control and reconciliation |
| zbus | User bus and systemd integration |
| zvariant | D-Bus wire types |
| tracing | Structured instrumentation |
| tracing-opentelemetry | Tracing integration |
| opentelemetry-otlp | Local export |
| thiserror | Domain errors |
| proptest | Property-based invariant tests |
| schemars | Optional JSON Schema interoperability |

## Pinnacle source and scope

The [main audit snapshot](https://github.com/pinnacle-comp/pinnacle/commit/12d0241ea6ef612d7e31596e4b2efb4c38565e83) is pinned to 12d0241ea6ef612d7e31596e4b2efb4c38565e83. Pinned wiki, Rust API and compositor implementation. The earlier v0.2.0 documentation links were superseded. The repository's 0.2.4 implementation remains a separate reference. Compatibility with the proposed client is unverified.

| Wiki topic | Pinned source | Contract |
| --- | --- | --- |
| [session](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/wiki/usage/important-software.md) | [resources/pinnacle-portals.conf](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/resources/pinnacle-portals.conf) | Declare terminal, panel, notifications, portals, authentication, lock and optional secret services. Check capabilities before launch. |
| [input](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/wiki/getting-started/running.md) | [api/rust/examples/default_config/main.rs](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/api/rust/examples/default_config/main.rs) | Super for native input. Test nested input separately to avoid host conflicts. Normalize keysyms and mouse button codes. |
| [focus](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/wiki/usage/focus.md) | [api/rust/src/output.rs](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/api/rust/src/output.rs) | Keep window focus on its current output. Switching outputs requires an explicit action. Pinnacle controls lock and non-window focus. |
| [ipc](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/wiki/usage/ipc.md) | [api/rust/src/client.rs](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/api/rust/src/client.rs) | Use PINNACLE_GRPC_SOCKET for native IPC. Only typed, allowlisted operations cross the proposed local D-Bus boundary. |
| [binds.groups](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/wiki/configuration/binds.md) | [api/rust/src/input.rs](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/api/rust/src/input.rs) | Resolve every binding to a defined group, description and action capability. |
| [binds.layers](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/wiki/configuration/binds.md) | [src/api/input/v1.rs](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/src/api/input/v1.rs) | Map the default layer to the native default. Require an exit from every modal layer and compositor-native quit and reload in each layer. |
| [binds.keys](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/wiki/configuration/binds.md) | [api/rust/src/input.rs](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/api/rust/src/input.rs) | Reject overlapping modifier masks within a layer for the same device and code, even across press and release. Disable binds while locked. |
| [windows.navigation](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/wiki/configuration/windows.md) | [api/rust/src/window.rs](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/api/rust/src/window.rs) | Use the first eligible geometry-ranked candidate. No candidate means no action. Keep exact app-ID rules local and nonblocking. |
| [processes](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/wiki/configuration/processes.md) | [api/rust/src/process.rs](https://github.com/pinnacle-comp/pinnacle/blob/12d0241ea6ef612d7e31596e4b2efb4c38565e83/api/rust/src/process.rs) | Pinnacle spawns interactive argv directly. Only systemd supervises services. Never launch the same process through both. |

### Provisional input and session example

The audit preview contains 29 bindings and 27 actions. Only 4 focus IDs are exposed for dispatch. This is an inactive test fixture for a single desktop. It does not supersede the repository's bindings, application choices or tag layout.

The modal state machine starts in default and runs independently of controller health. Super+n enters navigation. Unmodified Escape exits. H/J/K/L select left/down/up/right within an output. Shift selects an output instead. Both layers retain native Ctrl+Super+r for reload and Ctrl+Shift+Super+q for quit.

| From | Binding | To |
| --- | --- | --- |
| default | enter_nav | navigate |
| navigate | exit_nav | default |

Super, Shift, Ctrl, Alt, ISO Level 3 and ISO Level 5 each have required, forbidden and ignored states. An ignored modifier matches either value. Two registrations with the same layer, device and code conflict if any physical modifier state satisfies both masks.

The preview uses 4 tags, MasterStack, Xwayland compatibility and no initial window rules. Its replaceable examples include Alacritty, Waybar and Mako. Unit names below are placeholders.

| Process | Owner | Command or unit |
| --- | --- | --- |
| notifications | systemd | host-notifications.service |
| panel | systemd | host-panel.service |
| terminal | pinnacle | alacritty |

### Runtime failure and qualification

A client crash can trigger built-in fallback. Do not assume the intended bindings survived. A deadlock may leave callbacks unresponsive without triggering fallback. Register native recovery first and retain an independent session recovery path.

Synchronous wrappers can block and RPC failures can panic. Bound callbacks, prefer deadline-capable async calls and isolate blocking work. Timeout cannot reliably cancel it. Subscribe before taking the initial snapshot. On a new epoch discard stale events. Track requested and confirmed layers separately when readback is unavailable.

Initial budget targets are 5 ms for callback enqueue, 1000 ms for deadline-capable RPCs and 2000 ms for telemetry export with a queue of 256. These limits require host measurements.

The original pinnacle-main-contract.zip recorded 27/27 Python policy cases and 531441 modifier comparisons with 0 disagreements. Reproducible preview generation and TOML/XML parsing passed. The archive reported these checks as pending — original CUE module, Rust compilation, nested compositor integration. This document's CUE checks cover the architecture package only.

- Reconcile the audited pin with the repository API and descriptor versions before selecting a build.
- Validate the original module, generated Rust types and async API adapter against matching pinned sources.
- In a nested session test native recovery, input collisions, focus, session ownership, telemetry and rollback before installation.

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
