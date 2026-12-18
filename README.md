# Pinnacle desktop • single-profile CUE v0.18

One desired Arch Wayland desktop. No Kubernetes resources, deployment tiers, bar, tray or widget framework. This is a source package and generated configuration, with no installer side effects. Mako owns notifications. The silent notification demo stays inactive and has no notification archive or audible fallback.

## Repository layout

[The tree contract](.admin/contracts/tree/main.cue) defines the allowed root entries and
required package files. Run `python3 -I .admin/contracts/tree/check.py` before building.
Add `--index` to check what Git will commit. See [layout checks](.admin/contracts/tree/README.md)
for local exceptions and regression tests.

| Path | Contents |
| --- | --- |
| `src/cue/` | Desktop profile, platform constraints and renderers |
| `src/pinnacle_desktop/` | Python service modules |
| `src/proto/` | Upstream protobuf sources and license |
| `crates/` | Independently locked Rust crates for signal validation and the native extension |
| `generated/` | Desktop outputs, Python protobuf stubs, wire snapshot and render plan |
| `scripts/`, `tests/`, `docs/` | Build entry points, checks and fixtures, installation and audit notes |

Use a fresh checkout for this layout. The Python service units now run package modules.
Stage the matching `src/`, `generated/` and units together when upgrading an installation.
For manual module runs from the project root, use `PYTHONPATH=src:generated .venv/bin/python -m pinnacle_desktop.listener WindowFocused` with a verified session socket.

## Read the contract

- src/cue/app.cue binds one consumer value to platform.#System. src/cue/platform/main.cue defines its shape and src/cue/platform/policy.cue independently restricts it. profile is an alias of the privacy policy for the wire generator, not a second deployment.
- src/cue/platform/functions.cue unifies typed function signatures with their implementations. It generates a shared endpoint and per-role unit text using comprehensions. src/cue/platform/control.cue maps evidence-backed observations to advisory decisions. The functions experiment is enabled per file.
- src/cue/policy.cue admits three Pinnacle 0.2.4 bidirectional signal RPCs from a descriptor inventory. src/cue/render.cue emits matching Python Pydantic and Rust Serde/OTel projections. src/cue/outputs.cue adds Lua, TOML, service units, runtime constants, Collector YAML and initial assessment. The plan is materialized by experimental cue exp writefs. Inspect any changes before running.
- src/cue/platform/notification.cue constrains notification metadata. Runtime checks are implemented in crates/desktop-native/src/lib.rs. Python owns D-Bus, IDs, expiry, the user-unit query and sd_notify. Rust owns an OTLP log provider per process. One Tokio worker per engine does not limit the SDK's other threads. src/pinnacle_desktop/signals.py uses a single engine for three gRPC streams.
- [The upstream audit](docs/pinnacle-upstream.md) maps nine documentation topics to the v0.2.4 Rust and protobuf implementation. [src/cue/platform/pinnacle](src/cue/platform/pinnacle/) defines the desktop contract. [src/cue/app.cue](src/cue/app.cue) selects the bindings, output names and queue size.
- [generated/desktop.json](generated/desktop.json) is the Pinnacle section of the system profile. [generated/bindings.txt](generated/bindings.txt) is its terminal reference. Both describe the candidate configuration. The *registered* set is observable via Pinnacle's GetBindInfos RPC.
- The launch command still uses [generated/desktop.lua](generated/desktop.lua). [Rust](crates/signal-contract/src/pinnacle.rs) reads validated binding data and provides a bounded action queue. Its [registration adapter](crates/signal-contract/src/register.rs) is compiled in the upstream API probe. There is no installed Rust controller. The action queue has no exporter. The existing signals service handles window events separately.

## Window navigation

Print the bindings with `cat generated/bindings.txt` or render the projection directly with `cue export ./src/cue generated/wire.json -e 'plan.create."generated/bindings.txt".contents' --out text`. Use Super in a dedicated session and Alt when nested.

- Super+O opens the Fuzzel window picker. Titles and IDs travel through a local pipe with the cache disabled. Super+Space launches apps and Super+Return opens WezTerm. Windows with the exact WezTerm app ID open maximized from either launcher.
- Super+F maximizes, Super+Shift+F toggles fullscreen, Super+V floats and Super+Q closes. WezTerm also uses Super+F and Super+V by default. Use Ctrl+Shift+F for search and Ctrl+Shift+V for paste. Pane navigation remains in WezTerm.
- The laptop panel (eDP-1) starts at (0, 0) and HDMI-A-1 at (1920, 0). Both use their preferred mode and scale 1. Other connectors keep their display settings.
- Super+H and Super+L focus the nearest enabled monitor to the left or right, including an empty one. Super+Shift+H and Super+Shift+L move the focused window to eDP-1 or HDMI-A-1 and follow only after verifying arrival.
- Keyboard monitor changes carry the pointer to the same local position on the other display. This uses the existing keyd virtual pointer on Linux, with flat acceleration on that virtual device only. It requires two horizontally adjacent, equally sized outputs and existing write access to the virtual pointer. Without those conditions, keyboard focus still works. Nested sessions skip device access.
- Super+Tab and Super+Shift+Tab cycle forward and backward through mapped windows on the current monitor's active tag. Cycling wraps in layout order and transfers fullscreen after confirming focus. With no other eligible window, the current window stays as it is.
- Super+arrows select the first eligible window on the current output without wrapping. Super+left and right mouse buttons drag and resize.
- Brightness, volume and mute keysyms invoke the existing `$HOME/.local/bin/session osd` helper. It uses brightnessctl or wpctl, then notify-send for Mako. OpenTelemetry remains outside that path. Physical top-row mapping is the responsibility of keyd. The profile leaves F1–F10 available to applications.
- Reload with Super+Ctrl+R and quit with Super+Shift+E. Pinnacle treats these as global built-ins. Start in the default layer. Future modes require an entry from default and an unmodified Escape exit.

**Migrating existing windows.** This candidate replaces three tags with one internal active tag per output. It has no numbered shortcuts, visible tag labels or automatic app placement. Use a fresh session or first move every window to the first tag on its own output and verify membership before reloading. [Pinnacle reuses defunct tags in order](https://github.com/pinnacle-comp/pinnacle/blob/v0.2.4/src/output.rs#L148-L162). Reloading directly can leave windows on the other tags inaccessible. Back up the old configuration and tag assignments before a change.

## Inspect without installing

From the root with cue v0.18.0 on PATH and the included descriptor snapshot, run

    cue vet -c ./src/cue generated/wire.json
    cue export ./src/cue generated/wire.json -e desired
    cue export ./src/cue generated/wire.json -e delivery
    cue export ./src/cue generated/wire.json -e assessment
    cue export ./src/cue generated/wire.json tests/fixtures/drift.json -e assessment
    cue export ./src/cue generated/wire.json -e plan

Assessment is computed from supplied observations, never from desired defaults alone. Unobserved gives observe, healthy gives hold, failed gives review. Explicit states require nonempty evidence references. Those references are not independently authenticated. The sample is synthetic. No process is restarted by an assessment. View generated/desired.json and generated/assessment.json side by side.

The normal build runs `python tests/check_contract.py` to check the serialized projection, a modal fixture and invalid inputs. To repeat the upstream audit locally, set PINNACLE_SOURCE to an unpacked v0.2.4 source tree and run

    python tests/check_pinnacle_wire.py "$PINNACLE_SOURCE"
    tests/check-pinnacle-api.sh "$PINNACLE_SOURCE"

The first command compares 59 signatures to a descriptor built in a temporary directory. The second compiles the Rust registration bridge and API probe offline using the supplied lockfile with Snowcap disabled. It needs bubblewrap, protoc, a populated Cargo cache and the Rust toolchain.

## Reproduce

Use Python 3.12, uv, Lua with luac, Rust/Cargo and CUE 0.18.0. Export CUE_STABLE with the absolute path to the CUE executable. CUE_EDGE optionally points to a verified pinned build. Run uv sync --locked --python 3.12 then uv run --locked sh scripts/verify-toolchains.sh and sh scripts/native-check.sh. Rebuild in a clean checkout. The scripts regenerate trusted inputs and outputs in place. Check the packaged desktop files with `sha256sum -c docs/SHA256SUMS` before building. The manifest excludes itself and repository administration files.

The reference run used the official 0.18.0 binary and edge source 21137df930bb8c6184b82c03043fd18607e20ecd (Go 1.26.5, VCS stamping disabled). See [the historical test log](docs/TESTS.txt) for the original run. Compiler identity and source provenance must be verified separately. The packaged proto files are from https://github.com/pinnacle-comp/pinnacle/tree/v0.2.4/api/protobuf with their upstream license under src/proto/. Architecture adapted from https://github.com/cue-lang/cue-deployment-patterns/tree/app-abstraction/app-abstraction .

## Runtime limits

The default collector listens on 127.0.0.1:4317 without authentication. Other local processes may submit logs. Basic debug delivery produces batch summaries, which journald may retain. No durable queue, delivery guarantee or history viewer is included. No desktop action is triggered by incoming telemetry. The emitted fields omit message text, titles and app IDs. Numeric IDs and event timing are still sensitive. The diagnostic src/pinnacle_desktop/listener.py prints JSON when explicitly run.

Offline tests cover program generation, simulated RPCs, model parity, D-Bus method handling, Lua parsing and native extension load, rejection and shutdown. Unit syntax was checked with staged paths and a stand-in Collector executable. Real session ownership, Collector configuration and ingestion, graphical behavior, watchdog response, suspend and session lifecycle require host checks. The static service units are installer inputs. They require the prefix and Collector link described in the [installation prompt](docs/INSTALL-PROMPT.md). No existing notification owner should be replaced during installation.
