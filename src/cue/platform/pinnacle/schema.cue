// Package pinnacle models a reviewed subset of the v0.2.4 configuration API.
// The Rust package version alone cannot identify the compositor's dispatcher.
package pinnacle

#Contract: {
	schemaVersion: 1
	version:       "0.2.4"
	rustApi:       "0.2.0"
	session:       #Session
	input:         #Input
	focus:         #Focus
	ipc:           #IPC
	actions:       #Actions
	binds:         #Binds
	windows:       #Windows
	processes:     #Processes
	telemetry: {
		windowSignals: processes.signals.unit
		// Queue policy for the future Rust consumer. No action export in Lua.
		exportActions: false
		transport:     "otlp-grpc"
		inCallback:    "try_send"
		capacity:      int & >=1 & <=1024
		overflow:      "drop"
		onDisconnect:  "drop"
		payload:       "action-id"
	}
	// Default role tags per output. First tag is active on startup.
	tags:    ["terminal", "browser"]
	bar:     false
	widgets: false
}
