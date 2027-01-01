package platform

import pc "example.org/desktop/src/cue/platform/pinnacle"

#System: {
	pinnacle:      pc.#Contract
	otel:          {host: string, port: int & >=1024 & <=65535, protocol: "grpc", signals: ["logs", "traces"]}
	rust:          {runtime: "tokio", binding: "pyo3", workers: int & >=1 & <=4}
	python:        {runner: "uv", bus: "dbus-fast", loop: "asyncio"}
	notifications: {owner: pinnacle.session.notifications.bus, visual: bool, persistence: bool}
	systemd:       {scope: pinnacle.session.scope, watchdog: int & >=10 & <=120, startup: int & >=5 & <=60, stop: int & >=10 & <=60}
	privacy:       {destination: string, persist: bool, retain_title: bool, retain_app_id: bool}
}
