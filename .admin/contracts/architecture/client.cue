package architecture

// The comparison is the design judgement in the proposal, not a measurement.
#Score:  int & >=0 & <=10
#Rating: {criterion: #Text, rust: #Score, lua: #Score}
#Client: {
	primary:    "rust"
	lua:        {required: false, uses: ["probes", "experimental scripts"]}
	decision:   #Text
	tradeoff:   #Text
	transport:  #Text
	assessment: {kind: "subjective", maximum: 10, ratings: [...#Rating]}
	deployment: {
		lockfile:     "Cargo.lock"
		manifest:     "generated/desktop.json"
		launcher:     "pinnacle.toml"
		command:      ["<absolute-user-bin>/pinnacle-config"]
		invocation:   "precompiled"
		buildOnLogin: false
		valueOnly:    #Text
		rebuild:      #Text
		fallback:     #Text
	}
	candidates: [...{crate: #Text, purpose: #Text}]
	layout:     [...{path: #Text, purpose: #Text}]
}
_client: #Client & {
	decision:  "Choose Rust for the persistent configuration client. Generated domain types, exhaustive state transitions, typed handles and Result-based errors make API migrations easier to check during compilation and testing."
	tradeoff:  "Lua is simpler to edit and useful for standalone probes. Rust adds compilation and tooling overhead but provides compiler-assisted refactoring, Tokio, typed D-Bus integration, instrumentation and Cargo tests."
	transport: "Both clients run outside the compositor and use gRPC over a Unix socket. The choice concerns control and maintenance. No rendering or input-latency gain is assumed."
	assessment: ratings: [
		{criterion: "Contract enforcement", rust: 10, lua: 6},
		{criterion: "Runtime orchestration", rust: 9, lua: 6},
		{criterion: "Observability", rust: 9, lua: 5},
		{criterion: "Rapid iteration", rust: 6, lua: 10},
		{criterion: "Deployment reproducibility", rust: 9, lua: 7},
		{criterion: "Implementation simplicity", rust: 5, lua: 10},
	]
	deployment: {
		valueOnly: "For compatible value changes, re-export and validate the manifest, then reload the client without recompiling."
		rebuild:   "Rebuild and requalify when executable behavior, generated types, compiled identifier sets or API bindings change."
		fallback:  "Keep the last known good executable and its matching manifest together. Reject an incompatible pair before activation."
	}
	candidates: [
		{crate: "pinnacle-api", purpose: "Pinned compositor adapter"},
		{crate: "serde", purpose: "Typed projections"},
		{crate: "serde_json", purpose: "Validated JSON configuration boundary"},
		{crate: "tokio", purpose: "Async control and reconciliation"},
		{crate: "zbus", purpose: "User bus and systemd integration"},
		{crate: "zvariant", purpose: "D-Bus wire types"},
		{crate: "tracing", purpose: "Structured instrumentation"},
		{crate: "tracing-opentelemetry", purpose: "Tracing integration"},
		{crate: "opentelemetry-otlp", purpose: "Local export"},
		{crate: "thiserror", purpose: "Domain errors"},
		{crate: "proptest", purpose: "Property-based invariant tests"},
		{crate: "schemars", purpose: "Optional JSON Schema interoperability"},
	]
	layout: [
		{path: "src/cue/app.cue", purpose: "Select the one desktop profile"},
		{path: "src/cue/platform/pinnacle/", purpose: "Schema, domain policies and projections"},
		{path: "crates/runtime/Cargo.toml", purpose: "Build the proposed client"},
		{path: "crates/runtime/src/main.rs", purpose: "Bootstrap the client"},
		{path: "crates/runtime/src/contract.rs", purpose: "Decode and validate the manifest"},
		{path: "crates/runtime/src/state.rs", purpose: "Track epochs, mode and health separately"},
		{path: "crates/runtime/src/reconcile.rs", purpose: "Compare observations with intended changes"},
		{path: "crates/runtime/src/adapters/", purpose: "Separate Pinnacle, D-Bus, systemd and telemetry integration"},
		{path: "tests/", purpose: "Exercise invariants and adapter parity"},
	]
}
