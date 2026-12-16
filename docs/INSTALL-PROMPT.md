# Codex task for my Arch Linux desktop

Install and configure the attached pinnacle-desktop.zip as a separate, barless Pinnacle session on my Arch x86_64 machine. Work locally as my regular user. Follow applicable AGENTS.md. Execute the steps you can, verify the result and report remaining blockers. Preserve my current Hyprland session, login default, launcher and existing notification provider. Do not log me out, modify my shell startup, or install any global Python package. Keep changes local and reversible. Do not publish code or telemetry.

## 1. Inventory and prepare

Locate the supplied archive or extracted pinnacle-desktop folder. Read README.md, src/cue/*.cue, src/cue/platform/*.cue, src/cue/platform/pinnacle/*.cue and scripts/ before running them. Use bash for the command examples. Stage outside the live config. Check the desktop package with sha256sum -c docs/SHA256SUMS from the extracted root. Inventory pacman packages, XDG paths, available space, user manager, the active notification owner, existing Pinnacle configs, unit files, port 4317 and Collector services. Never print notification contents, environment dumps or credentials. Back up existing paths that will change with timestamps and permissions. Record every path, previous unit state and reversal step. Leave unrelated changes untouched. Never overwrite a customized installation silently.

Use trusted Arch packages where available. Check availability and versions for git, base-devel, uv, CPython 3.12, Rust/Cargo, Lua with luac, WezTerm, Fuzzel and OpenTelemetry Collector with the OTLP receiver and debug exporter. Avoid partial upgrades. Use normal authorization for privileged package installs. Review AUR PKGBUILDs and sources before any unprivileged build. Pinnacle upstream documents pinnacle-comp in AUR. Target v0.2.4 with its matching Lua API and protobuf files. Verify Lua module resolution and the installed API against the bundled protocol. If versions differ, keep the experiment isolated until the bindings, Lua behavior and tests match. No blind upgrade to Git HEAD.

Use a verified official Linux amd64 CUE 0.18.0 executable for CUE_STABLE. Check its release checksum or signature. Do not replace the system cue. If an edge toolchain is available, verify its source is cue-lang/cue commit 21137df930bb8c6184b82c03043fd18607e20ecd and set CUE_EDGE to its absolute path. Otherwise leave CUE_EDGE unset and report that lane skipped. Do not fetch a floating branch as the reference compiler.

## 2. Build at the final prefix

Copy the reviewed project, including .admin/, .github/ and .gitignore, to ~/.local/share/pinnacle-desktop with a private directory mode. Build the virtual environment there, never move an existing venv. Preserve any previous installation for rollback. In that directory, set CUE_STABLE to the verified absolute binary and export it. Run the following with bash and stop on failures.

    set -euo pipefail
    export PATH="$(dirname "$CUE_STABLE"):$PATH"
    uv sync --locked --python 3.12
    uv run --locked sh scripts/verify-toolchains.sh
    sh scripts/native-check.sh
    PYTHONPATH=src:generated .venv/bin/python -c 'import desktop_native, pinnacle_desktop.signals, pinnacle_desktop.notify_demo'
    "$CUE_STABLE" export ./src/cue generated/wire.json tests/fixtures/drift.json -e assessment

Check generated/ against the original archive. Explain any drift before use. Run scripts/native-check.sh again after any uv sync because uv may prune the locally built PyO3 extension. The actual services launch the virtual environment's Python directly. Avoid Cargo or pip work during desktop startup.

## 3. Configure services without taking over the current desktop

Resolve the verified Collector executable (otelcol or compatible distribution). Create bin/otelcol beneath the project as a symlink to its absolute executable if free. Validate with bin/otelcol validate --config=generated/collector.yaml or the equivalent supported by that release. Check for a conflicting 4317 listener before launch. Never send synthetic or real data to an unidentified listener. Verify that only the intended loopback receiver is enabled and that no external exporter is active. Reject unsafe environment overrides. The basic debug exporter is for local smoke testing. Journal summaries can persist.

Stage generated/desktop-*.service under the user systemd directory, respecting XDG_CONFIG_HOME. Run systemd-analyze --user verify on the actual paths, then systemctl --user daemon-reload. These are static units. Do not enable them globally or attach them to default.target. Start desktop-collector.service only if the port is free and there is no conflicting installation. Verify the unit and listening address.

Test the notification server with its private name only. From the project root start PYTHONPATH=src:generated .venv/bin/python -m pinnacle_desktop.notify_demo --native as a temporary process, keep its PID and wait for org.example.DesktopNotifyDemo. Use a synthetic notification only.

    busctl --user call org.example.DesktopNotifyDemo /org/freedesktop/Notifications org.freedesktop.Notifications Notify 'susssasa{sv}i' Demo 0 '' test synthetic 0 0 1000

Verify a nonzero ID, expiry and a Collector batch count. Terminate just that test process with SIGTERM. Confirm the original org.freedesktop.Notifications owner is unchanged. Check sender shutdown and Collector errors. Do not claim an end-to-end pass from a successful D-Bus reply alone.

## 4. Stage Pinnacle and test the session boundary

Keep generated/pinnacle.toml and generated/desktop.lua together. Stage them as a dedicated directory under the user's XDG config root, for example pinnacle-desktop. Set PINNACLE_CONFIG_DIR to that absolute directory only for this launch. Test the supplied Lua config in an isolated nested compositor. Before replacing a multi-tag configuration, follow the window migration note in README.md. Use Alt in a nested window and Super in a real session. Compare registered bindings with generated/bindings.txt. Check the picker, focus, window states, moves, reload and quit. Confirm the session helper, keyd mappings and Mako availability before testing hardware controls. Verify the outer desktop survives exit. Do not infer session readiness from syntax checking. Keep the host locker active. Verify real-session lock, suspend, portal and recovery behavior before suggesting daily use.

Run PYTHONPATH=src:generated .venv/bin/python -m pinnacle_desktop.signals with PINNACLE_GRPC_SOCKET obtained from the intended running compositor, for example from its child terminal. Check ownership and socket path. Create, focus and close synthetic windows. Verify reception and export without retaining titles or application IDs. Avoid importing a nested session's environment into the global user manager. For a dedicated Pinnacle login, configure session-bound startup and teardown using the installed session integration. Make the verified socket available only to desktop-signals.service via a user-only runtime drop-in or equivalent. Start it after socket creation and stop it at session exit. Remove stale socket state. Preserve Hyprland as the default. If no graphical session is accessible, complete the offline steps and report the exact commands remaining for the live check.

## 5. Activation and rollback

The generated desktop-notify.service claims the real desktop notification name and discards notification text. It suppresses banners, including important ones, and offers no history or actions. Leave it staged and inactive until I explicitly opt into this behavior for the dedicated Pinnacle session. Never evict a running provider. Verify there is no remaining shared user session depending on that provider before any later switch. If the name is busy, stop the trial service and report the conflict.

On failed activation, stop only processes and units started by this task, restore prior files and unit states, reload the user manager and verify the original desktop and notification owner. Do not delete existing user files or remove shared packages. Finish with installed versions, changed paths, service status, qualification and live test results, outstanding issues, the exact nested launch command, and precise rollback commands. Separate observed evidence from assumptions.
