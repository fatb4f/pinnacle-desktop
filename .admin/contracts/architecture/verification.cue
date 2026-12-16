@experiment(functions)

package architecture

#Verification: {
	contract: ["check-finite-projection", "evaluate-dispatch-guards"]
	runtimePending: [
		"compare-generated-rust-to-reference",
		"roundtrip-serde-and-dbus",
		"reject-narrowing-and-unknown-identifiers",
		"check-epoch-and-lock-again-at-execution",
		"read-back-focus-after-mutation",
		"qualify-nested-session-and-rollback",
	]
	ifSteelEnabled: ["roundtrip-supported-values", "test-cycles-stale-handles-and-limits", "test-reload-rollback"]
	targets:        {mappingCoveragePercent: 100, silentTruncations: 0, unauthorizedMutations: 0, generatedDrift: 0}
}
_verification: #Verification

// Independent expected table. Changing a prefix or widening the domain
// must not silently change the expected results.
_expected: [
	{direction: "Left", native: "FocusLeft", id: "focus_left"},
	{direction: "Right", native: "FocusRight", id: "focus_right"},
	{direction: "Up", native: "FocusUp", id: "focus_up"},
	{direction: "Down", native: "FocusDown", id: "focus_down"},
]
_sample: #Request & {
	action:        *"focus_left" | string
	phase:         *"ready" | #Phase
	lock:          *"unlocked" | "locked" | "unknown"
	epoch:         *10 | uint64
	observedEpoch: *10 | uint64
	authorized:    *true | bool
	fresh:         *true | bool
	sameOutput:    *true | bool
	eligible:      *true | bool
	queueFull:     *false | bool
}
_cases: {
	for row in _expected {
		(row.id): {change: {action: row.id}, want: "enqueue"}
	}
	unknown:         {change: {action: "unknown"}, want: "deny"}
	nativeOnly:      {change: {action: "Quit"}, want: "deny"}
	locked:          {change: {lock: "locked"}, want: "deny"}
	unverifiable:    {change: {lock: "unknown"}, want: "deny"}
	stale:           {change: {observedEpoch: 9}, want: "deny"}
	degraded:        {change: {phase: "degraded"}, want: "deny"}
	noCaller:        {change: {authorized: false}, want: "deny"}
	lostObservation: {change: {fresh: false}, want: "deny"}
	missing:         {change: {eligible: false}, want: "noop"}
	crossOutput:     {change: {sameOutput: false}, want: "noop"}
	saturated:       {change: {queueFull: true}, want: "busy"}
	denyFirst:       {change: {queueFull: true, authorized: false}, want: "deny"}
}

evaluation: {
	scope:   "synthetic-reference-only"
	mapping: _rows & _expected
	cases: {for name, test in _cases {
		(name): test.want & _decide(_sample & test.change)
	}}
	counts: {mappings: len(mapping), dispatch: len(cases)}
}
