package pinnacle

#Session: {
	manager: "uwsm"
	scope:   "user"
	capabilities: {
		// Outputs of this catalog are logical dependencies, not health claims.
		osd:          "osd"
		terminal:     "terminal"
		credentials:  "external"
		connectivity: "external"
		windows:      "WindowService"
		outputs:      "OutputService"
		layers:       "InputService"
		config:       "PinnacleService"
	}
	notifications: {
		bus:        "org.freedesktop.Notifications"
		provider:   "mako"
		silentDemo: "inactive"
	}
	// External integration requirements. Never spawn a second broker or agent.
	portals:       {fallback: "gtk", screencast: "wlr", secret: "gnome-keyring"}
	authorization: "external-polkit-agent"
}
