package desktop

import "example.org/desktop/src/cue/platform"

// One user's desired state, evaluated alongside the wire descriptors.
desired: platform.#System & {
	pinnacle: {
		version: "0.2.4"
		windows: outputs: {
			internal: "eDP-1"
			external: "HDMI-A-1"
			position: external: x: 1920
		}
		telemetry: capacity: 64
		binds: {
			layers: ["default"]
			keys: [
				{layer: "default", mods: "mod", key: "Return", action: "Terminal"},
				{layer: "default", mods: "mod", key: "space", action: "Launcher"},
				{layer: "default", mods: "mod", key: "o", action: "Overview"},
				{layer: "default", mods: "mod", key: "q", action: "Close"},
				{layer: "default", mods: "mod", key: "v", action: "Float"},
				{layer: "default", mods: "mod", key: "f", action: "Maximize"},
				{layer: "default", mods: "mod+shift", key: "f", action: "Fullscreen"},
				for direction in ["Left", "Right", "Up", "Down"] {
					{layer: "default", mods: "mod", key: direction, action: "Focus\(direction)"}
				},
				{layer: "default", mods: "mod", key: "Tab", action: "CycleNext"},
				{layer: "default", mods: "mod+shift", key: "Tab", action: "CyclePrev"},
				{layer: "default", mods: "mod", key: "h", action: "MonitorLeft"},
				{layer: "default", mods: "mod", key: "l", action: "MonitorRight"},
				{layer: "default", mods: "mod+shift", key: "h", action: "MoveInternal"},
				{layer: "default", mods: "mod+shift", key: "l", action: "MoveExternal"},
				{layer: "default", mods: "mod", key: "btn_left", action: "MoveGrab"},
				{layer: "default", mods: "mod", key: "btn_right", action: "ResizeGrab"},
				{layer: "default", mods: "none", key: "XF86MonBrightnessUp", action: "BrightnessUp"},
				{layer: "default", mods: "none", key: "XF86MonBrightnessDown", action: "BrightnessDown"},
				{layer: "default", mods: "none", key: "XF86AudioRaiseVolume", action: "VolumeUp"},
				{layer: "default", mods: "none", key: "XF86AudioLowerVolume", action: "VolumeDown"},
				{layer: "default", mods: "none", key: "XF86AudioMute", action: "Mute"},
				{layer: "default", mods: "mod+ctrl", key: "r", action: "Reload"},
				{layer: "default", mods: "mod+shift", key: "e", action: "Quit"},
			]
		}
	}
	otel:          {host: "127.0.0.1", port: 4317, protocol: "grpc", signal: "logs"}
	rust:          {runtime: "tokio", binding: "pyo3", workers: 1}
	python:        {runner: "uv", bus: "dbus-fast", loop: "asyncio"}
	notifications: {owner: "org.freedesktop.Notifications", visual: false, persistence: false}
	systemd:       {scope: "user", watchdog: 30, startup: 15, stop: 15}
}
profile:  desired.privacy
delivery: platform.Project(desired)
