package desktop

// External actions contract (desktop.external-actions/v1).
// Unified into desired.pinnacle in app.cue so action exec specs, layers, and
// modal bindings have one authoritative source in package desktop and are
// validated against platform/pinnacle.#Actions and #Contract.
externalActions: {
	schema: "desktop.external-actions/v1"
	layers: ["system"]
	actions: {
		Passage: {
			group:       "Apps"
			capability:  "credentials"
			description: "Pick a password from Passage"
			bind: {layer: "default", mods: "mod", key: "p"}
			exec: {kind: "app2unit", slice: "a", homeRelative: ".local/bin/passage-fuzzel", args: []}
		}
		WifiMenu: {
			group:       "Apps"
			capability:  "connectivity"
			description: "Wi-Fi quick menu"
			bind: {layer: "system", mods: "none", key: "w"}
			exec: {kind: "app2unit", slice: "a", argv: ["/usr/bin/iwmenu", "-l", "fuzzel"]}
		}
		WifiTui: {
			group:       "Apps"
			capability:  "connectivity"
			description: "Wi-Fi TUI (impala)"
			bind: {layer: "system", mods: "shift", key: "w"}
			exec: {kind: "wezterm-tui", slice: "a", argv: ["/usr/bin/impala"]}
		}
		BluetoothMenu: {
			group:       "Apps"
			capability:  "connectivity"
			description: "Bluetooth quick menu"
			bind: {layer: "system", mods: "none", key: "b"}
			exec: {kind: "app2unit", slice: "a", argv: ["/usr/bin/bzmenu", "-l", "fuzzel"]}
		}
		BluetoothTui: {
			group:       "Apps"
			capability:  "connectivity"
			description: "Bluetooth TUI (bluetui)"
			bind: {layer: "system", mods: "shift", key: "b"}
			exec: {kind: "wezterm-tui", slice: "a", argv: ["/usr/bin/bluetui"]}
		}
		AudioMenu: {
			group:       "Apps"
			capability:  "connectivity"
			description: "Audio quick menu"
			bind: {layer: "system", mods: "none", key: "a"}
			exec: {kind: "app2unit", slice: "a", argv: ["/usr/bin/pwmenu", "-l", "fuzzel"]}
		}
		AudioTui: {
			group:       "Apps"
			capability:  "connectivity"
			description: "Audio mixer TUI (wiremix)"
			bind: {layer: "system", mods: "shift", key: "a"}
			exec: {kind: "wezterm-tui", slice: "a", argv: ["/usr/bin/wiremix"]}
		}
		VpnTui: {
			group:       "Apps"
			capability:  "connectivity"
			description: "WireGuard VPN TUI"
			bind: {layer: "system", mods: "none", key: "v"}
			exec: {kind: "wezterm-tui", slice: "a", argv: ["/usr/bin/sudo", "/usr/bin/tui-wireguard"]}
		}
	}
	modalEntries: [
		{layer: "default", mods: "mod", key: "s", action: "EnterLayer", target: "system"},
		{layer: "system", mods: "none", key: "Escape", action: "ExitLayer"},
	]
}
