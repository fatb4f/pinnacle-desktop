@experiment(functions)

package modules

import desktop "example.org/desktop/src/cue:desktop"

// Only these options belong to the proposed Lua projection. Leave renderer,
// fonts, shell and user key mappings to WezTerm and the local configuration.
#Config: {
	enable_wayland: true
	enable_tab_bar: false
}

#Profile: {
	config:  #Config
	binding: {layer: "default", mods: "mod", key: "Return", action: "Terminal"}
	launch: {
		owner:     "pinnacle"
		lifecycle: "on-demand"
		argv:      ["wezterm", "--config", "enable_tab_bar=\(config.enable_tab_bar)", "start", "--always-new-process"]
	}
	privacy: {destination: "local", persist: false, retain_title: false, retain_app_id: false}
}

// Fail on a changed provider or a divergent launch command.
profile: #Profile & {
	let pc = desktop.desired.pinnacle
	let role = pc.actions.Terminal.capability & "terminal"
	let provider = pc.session.capabilities[role] & "terminal"
	launch:  pc.processes[provider]
	binding: [for b in pc.binds.keys if b.action == "Terminal" && b.layer == "default" {b}][0]
	privacy: desktop.desired.privacy
}

#RenderFn: func(options: #Config) -> string

_render: func(options: #Config) -> string: """
	local wezterm = require 'wezterm'
	local config = wezterm.config_builder()
	config.enable_wayland = \(options.enable_wayland)
	config.enable_tab_bar = \(options.enable_tab_bar)
	return config

	"""

#Render: #RenderFn & _render
