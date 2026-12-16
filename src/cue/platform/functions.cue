@experiment(functions)

package platform

import "strings"

#Endpoint:   {listen: string, exporter: string}
#EndpointFn: func(cfg: #System) -> #Endpoint
_endpoint: #EndpointFn & (func(cfg: #System) -> #Endpoint: {
	listen:   "\(cfg.otel.host):\(cfg.otel.port)"
	exporter: "http://\(listen)"
})
#UnitFn: func(cfg: #System, role: "notify" | "signals") -> string
_unit: #UnitFn & (func(cfg: #System, role: "notify" | "signals") -> string: {
	let mode = {notify: "notify", signals: "exec"}
	let commands = {notify: "notify_demo --native --claim", signals: "signals"}
	let watch = "NotifyAccess=main\nWatchdogSec=\(cfg.systemd.watchdog)s"
	let extras = {notify: watch, signals: "RestartSec=4s"}
	let path = "%h/.local/share/pinnacle-desktop"
	let header = {notify: "RestartSec=3s", signals: "Environment=PYTHONUNBUFFERED=1"}
	let result = """
		[Unit]
		Description=Pinnacle desktop \(role)
		Wants=desktop-collector.service
		After=desktop-collector.service
		PartOf=graphical-session.target
		After=dbus.socket

		[Service]
		Type=\(mode[role])
		WorkingDirectory=\(path)
		Environment=PYTHONPATH=\(path)/src:\(path)/generated
		ExecStart=\(path)/.venv/bin/python -u -m pinnacle_desktop.\(commands[role])
		TimeoutStartSec=\(cfg.systemd.startup)s
		TimeoutStopSec=\(cfg.systemd.stop)s
		Restart=on-failure
		\(header[role])
		\(extras[role])
		UMask=0077
		NoNewPrivileges=true
		"""
	result
})
#Artifacts: {
	endpoint: #Endpoint
	units:    {notify: string, signals: string}
	tags:     string
	workers:  int
}
#Project: func(cfg: #System) -> #Artifacts
Project: #Project & (func(cfg: #System) -> #Artifacts: {
	endpoint: _endpoint(cfg)
	units:    {for name in ["notify", "signals"] {(name): _unit(cfg, name)}}
	tags:     strings.Join([for name in cfg.pinnacle.tags {"\"\(name)\""}], ", ")
	workers:  cfg.rust.workers
})
