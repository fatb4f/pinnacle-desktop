package desktop

plan: create: {
	"generated/desired.json": contents: desired
	"generated/native.rs": {
		encoding: "text"
		contents: """
			const ENDPOINT: &str = "\(delivery.endpoint.exporter)";
			const WORKERS: usize = \(delivery.workers);
			"""
	}
	"generated/collector.yaml": {
		encoding: "yaml"
		contents: {
			receivers: otlp: protocols: grpc: endpoint: delivery.endpoint.listen
			exporters: debug: verbosity: "basic"
			service: pipelines: {
				for sig in desired.otel.signals {
					(sig): {receivers: ["otlp"], exporters: ["debug"]}
				}
			}
		}
	}
	for name, unit in delivery.units {
		"generated/desktop-\(name).service": {encoding: "text", contents: unit + "\n"}
	}
	"generated/pinnacle.toml": {encoding: "text", contents: "run = [\"pinnacle-config\"]\n"}
}
plan: create: "generated/assessment.json": contents: assessment

plan: create: {
	"generated/bus.py": {
		encoding: "text"
		contents: """
			NAME = "\(desired.notifications.owner)"
			PATH = "/" + NAME.replace(".", "/")
			"""
	}
	"generated/desktop-collector.service": {
		encoding: "text"
		contents: """
			[Unit]
			Description=Pinnacle loopback OTLP collector
			PartOf=graphical-session.target

			[Service]
			Type=exec
			WorkingDirectory=%h/.local/share/pinnacle-desktop
			ExecStart=%h/.local/share/pinnacle-desktop/bin/otelcol --config=generated/collector.yaml
			Restart=on-failure
			RestartSec=5s
			TimeoutStopSec=\(desired.systemd.stop)s
			NoNewPrivileges=true
			UMask=0077

			"""
	}
}
