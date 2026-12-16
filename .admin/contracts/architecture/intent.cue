package architecture

// Every choice records why it matters and the alternative it displaces.
#Text: string & =~"[^[:space:]]"
#Choice: {
	topic:    #Text
	decision: #Text
	reason:   #Text
	tradeoff: #Text
}
#Intent: {
	title:     #Text
	problem:   #Text
	objective: #Text
	scope:     #Text
	origin: {
		repository: "https://github.com/fatb4f/pinnacle-desktop"
		umbrella:   1
		proposal:   2
		sources: {
			functions: "https://github.com/cue-lang/cue/discussions/4484"
			serde:     "https://serde.rs/data-model.html"
			steel:     "https://docs.rs/steel-core/latest/steel/rvals/"
		}
	}
	choices: [#Choice, #Choice, #Choice, #Choice, #Choice]
}
_intent: #Intent & {
	title:     "Pinnacle desktop control and language boundaries"
	problem:   "Maintaining separate action tables and conversion rules across languages risks inconsistent desktop behavior. The current telemetry extension also ties Python packaging to native builds."
	objective: "Define each desktop operation once, make Rust responsible for checking and applying it, and let Python administer the session independently. The first reference example is directional focus on the current output."
	scope:     "One Arch Linux Wayland desktop. This proposal specifies a migration. It installs no controller, changes no bindings and activates no service."
	choices: [
		{
			topic:    "Deterministic projection"
			decision: "Evaluate typed CUE functions during generation and testing. Enumerate finite domains and project exhaustive Rust matches with independent expected fixtures."
			reason:   "A single mapping can produce the action registry, allowed IDs and conversion tests. The controller has no per-event dependency on a CUE evaluator."
			tradeoff: "CUE functions are experimental. Pin the evaluator and check external implementations separately. A CUE signature cannot prove Rust or Scheme behavior."
		},
		{
			topic:    "Shared representation"
			decision: "Use Rust domain types as the common runtime model. Serde handles data encoding, zvariant supplies D-Bus signatures and checked adapters enforce narrower semantic types."
			reason:   "A valid string on the wire can still be an unknown or unauthorized action. Keep domain validation separate from decoding."
			tradeoff: "Each projection needs parity tests. Untagged JSON would lose Scheme distinctions and cannot carry a live procedure."
		},
		{
			topic:    "Process boundary"
			decision: "Move the single config owner to Rust and expose a narrow user-bus interface to Python. Keep Pinnacle's native Unix gRPC connection inside the controller."
			reason:   "Python can restart independently and consume generated introspection data. The process boundary removes the need for a Python extension in the proposed control path."
			tradeoff: "IPC adds serialization and failure modes. The user bus alone does not isolate same-user processes. Recheck caller and session authority in Rust."
		},
		{
			topic:    "Programmable policy"
			decision: "Start with finite rules. Introduce a Rust-hosted Steel worker only for stateful behavior that static tables cannot express conveniently."
			reason:   "Scheme can propose an action from a snapshot while the controller retains mutation authority."
			tradeoff: "A worker shares process failures. A separate process costs IPC but permits isolation and restart. A Python-hosted VM suits experiments and couples policy availability to Python."
		},
		{
			topic:    "Native Python packaging"
			decision: "Defer PyO3 until a measured workload requires in-process Rust and Python. Evaluate Maturin separately if an extension or executable must ship in a wheel."
			reason:   "Cargo can build the controller and Python can use typed IPC without a shared interpreter ABI."
			tradeoff: "Existing signal and notification consumers still need their native telemetry path until replacement and rollback are qualified."
		},
	]
}

// Directed edges distinguish configuration, runtime requests, observations
// and the optional policy path. Endpoints must resolve to actual owners.
#Delivery: {
	owners: {
		cue:      "Desired state, admissible values and reference projections"
		rust:     "Sole configuration client, authorization, queue and mutation attempts"
		pinnacle: "Actual window state, native recovery and observed focus"
		python:   "Administration, service health and typed requests"
		systemd:  "User service lifecycle"
		otel:     "Loss-tolerant observation with no control authority"
		steel:    "Optional decision proposals with no compositor authority"
	}
	edges: [...{
		from:    string
		to:      string
		phase:   "build" | "runtime" | "deferred"
		via:     #Text
		payload: #Text
	}]
}
_delivery: #Delivery & {
	edges: [
		{from: "cue", to: "rust", phase: "build", via: "code generation", payload: "Domain types, checked conversions and finite action tables"},
		{from: "cue", to: "python", phase: "build", via: "code generation", payload: "D-Bus introspection XML, client models and test vectors"},
		{from: "cue", to: "systemd", phase: "build", via: "projection", payload: "User service definitions without a duplicate Pinnacle config"},
		{from: "python", to: "systemd", phase: "runtime", via: "user bus", payload: "Service state queries"},
		{from: "python", to: "rust", phase: "runtime", via: _projections.bus.interface, payload: "Status, bindings or an action ID"},
		{from: "rust", to: "python", phase: "runtime", via: _projections.bus.interface, payload: "Replies and completion signals correlated by ticket"},
		{from: "rust", to: "pinnacle", phase: "runtime", via: _baseline.controller.transport, payload: "Validated focus request"},
		{from: "pinnacle", to: "rust", phase: "runtime", via: _baseline.controller.transport, payload: "Signals and readback of actual focus"},
		{from: "rust", to: "otel", phase: "runtime", via: _baseline.telemetry.protocol, payload: "Bounded, redacted observations"},
		{from: "rust", to: "steel", phase: "deferred", via: "IntoSteelVal", payload: "Snapshot with epoch and eligible action IDs"},
		{from: "steel", to: "rust", phase: "deferred", via: "FromSteelVal", payload: "One candidate action or abstention"},
	]
}
