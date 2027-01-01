package desktop

import (
	"list"
	"example.org/desktop/src/cue/platform"
)

// One user's desired state, evaluated alongside the wire descriptors.
desired: platform.#System & {
	pinnacle: {
		version: "0.2.4"
		windows: outputs:    {internal: "eDP-1", external: "HDMI-A-1"}
		telemetry: capacity: 64
		actions: {
			for id, a in externalActions.actions {
				(id): {
					group:       a.group
					capability:  a.capability
					description: a.description
					exec:        a.exec
				}
			}
		}
		binds: {
			layers: list.Concat([["default"], externalActions.layers])
			keys: [
				{layer: "default", mods: "mod", key: "Return", action: "Terminal"},
				for id, a in externalActions.actions {
					a.bind & {action: id}
				},
				{layer: "default", mods: "mod", key: "q", action: "Close"},
				{layer: "default", mods: "mod", key: "v", action: "Float"},
				{layer: "default", mods: "mod", key: "f", action: "Maximize"},
				{layer: "default", mods: "mod+shift", key: "f", action: "Fullscreen"},
				for direction in ["Left", "Right", "Up", "Down"] {
					{layer: "default", mods: "mod", key: direction, action: "Focus\(direction)"}
				},
				{layer: "default", mods: "mod", key: "h", action: "FocusInternal"},
				{layer: "default", mods: "mod", key: "l", action: "FocusExternal"},
				{layer: "default", mods: "mod+shift", key: "h", action: "MoveInternal"},
				{layer: "default", mods: "mod+shift", key: "l", action: "MoveExternal"},
				{layer: "default", mods: "mod", key: "space", action: "WindowSwitcher"},
				{layer: "default", mods: "mod", key: "1", action: "TagTerminal"},
				{layer: "default", mods: "mod", key: "2", action: "TagBrowser"},
				{layer: "default", mods: "mod+ctrl", key: "1", action: "ToggleTagTerminal"},
				{layer: "default", mods: "mod+ctrl", key: "2", action: "ToggleTagBrowser"},
				{layer: "default", mods: "mod+shift", key: "1", action: "MoveToTagTerminal"},
				{layer: "default", mods: "mod+shift", key: "2", action: "MoveToTagBrowser"},
				{layer: "default", mods: "mod", key: "Tab", action: "TagPrevious"},
				{layer: "default", mods: "mod", key: "btn_left", action: "MoveGrab"},
				{layer: "default", mods: "mod", key: "btn_right", action: "ResizeGrab"},
				{layer: "default", mods: "none", key: "XF86MonBrightnessUp", action: "BrightnessUp"},
				{layer: "default", mods: "none", key: "XF86MonBrightnessDown", action: "BrightnessDown"},
				{layer: "default", mods: "none", key: "XF86AudioRaiseVolume", action: "VolumeUp"},
				{layer: "default", mods: "none", key: "XF86AudioLowerVolume", action: "VolumeDown"},
				{layer: "default", mods: "none", key: "XF86AudioMute", action: "Mute"},
				for entry in externalActions.modalEntries {entry},
				{layer: "default", mods: "mod+ctrl", key: "r", action: "Reload"},
				{layer: "default", mods: "mod+shift", key: "e", action: "Quit"},
			]
		}
	}
	otel:          {host: "127.0.0.1", port: 4317, protocol: "grpc", signals: ["logs", "traces"]}
	rust:          {runtime: "tokio", binding: "pyo3", workers: 1}
	python:        {runner: "uv", bus: "dbus-fast", loop: "asyncio"}
	notifications: {owner: "org.freedesktop.Notifications", visual: false, persistence: false}
	systemd:       {scope: "user", watchdog: 30, startup: 15, stop: 15}
}
profile:  desired.privacy
delivery: platform.Project(desired)
