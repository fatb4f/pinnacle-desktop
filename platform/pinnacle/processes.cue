package pinnacle

// Each role has exactly one owner and one launch path. No shell commands.
// The overview runs a transient, piped dmenu invocation of the launcher.
#Processes: {
	osd:       {owner: "pinnacle", lifecycle: "on-demand", homeRelative: ".local/bin/session", args: ["osd"]}
	terminal:  {owner: "pinnacle", lifecycle: "on-demand", argv: ["wezterm", "--config", "enable_tab_bar=false", "start", "--always-new-process"]}
	launcher:  {owner: "pinnacle", lifecycle: "on-demand", argv: ["fuzzel"]}
	mako:      {owner: "systemd", unit: "mako.service"}
	collector: {owner: "systemd", unit: "desktop-collector.service"}
	signals:   {owner: "systemd", unit: "desktop-signals.service"}
}
