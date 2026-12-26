package pinnacle

// Each role has exactly one owner and one launch path. No shell commands.
#Processes: {
	osd:       {owner: "pinnacle", lifecycle: "on-demand", kind: "osd", homeRelative: ".local/bin/session", args: ["osd"]}
	terminal:  {owner: "pinnacle", lifecycle: "on-demand", kind: "app2unit", slice: "a", argv: ["/usr/bin/wezterm", "start"]}
	mako:      {owner: "systemd", unit: "mako.service"}
	collector: {owner: "systemd", unit: "desktop-collector.service"}
	signals:   {owner: "systemd", unit: "desktop-signals.service"}
}
