package architecture

// Snapshot and migration target are distinct. This package owns no session.
#Repository: {
	commit:             "131fa08c7d4d650d1d1b4242ff709383e19c95a4"
	apiVersion:         "0.2.4"
	launch:             "generated/desktop.lua"
	binding:            "pyo3"
	builder:            "maturin"
	adapter:            "The Rust registration adapter is a probe. No Rust controller is installed by that configuration"
	telemetryConsumers: ["signal", "notification"]
	scope:              "Repository snapshot, not a live host observation"
	evidence:           [...string]
}
_repository: {
	evidence: ["app.cue", "platform/main.cue", "native/Cargo.toml", "pyproject.toml", "README.md"]
}

#Baseline: {
	contract: {
		language:       "v0.18.0"
		experiment:     "functions"
		use:            "build-and-test"
		invokePerEvent: false
	}
	controller: {
		language:       "rust"
		build:          "cargo"
		runtime:        "tokio"
		configOwners:   1
		compositor:     "pinnacle-api"
		transport:      "grpc-unix"
		codecs:         ["serde", "zvariant"]
		adminServer:    "zbus"
		nativeRecovery: ["reload", "quit"]
	}
	admin: {
		runner:           "uv"
		client:           "dbus-fast"
		loop:             "asyncio"
		responsibilities: ["vet-export", "health", "typed-requests", "systemd-user"]
		embeddedPython:   false
	}
	lifecycle: {supervisor: "systemd-user", duplicatePinnacleConfig: false}
	telemetry: {
		protocol:    "otlp-grpc"
		endpoint:    "127.0.0.1:4317"
		authority:   false
		onOverflow:  "drop-and-count"
		attributes:  ["action_id", "result", "layer", "duration_ms"]
		retainTitle: false
		retainAppID: false
	}
	requires: {steel: false, pyo3: false, maturin: false}
	migration: {
		beforeRemovingExtension: [...string]
		cutover:                 "replace-single-owner-after-parity"
		parityVerified:          false
		nestedSessionVerified:   false
		revisionReconciled:      false
		removeExistingExtension: parityVerified && nestedSessionVerified && revisionReconciled
		rollbackWhen:            "Recovery, observed focus or telemetry regresses after cutover."
		rollback:                "restore-previous-config-and-telemetry-path"
	}
}
_baseline: #Baseline & {
	migration: beforeRemovingExtension: [
		"Replace the native telemetry calls in the signal and notification consumers.",
		"Compare redaction, error, backpressure and shutdown behavior.",
		"Verify telemetry delivery, native recovery and focus readback in a nested session.",
		"Reconcile the pinned API and descriptors with the selected upstream revision.",
	]
}
