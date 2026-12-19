@experiment(functions)

package architecture

#Verification: {
	reference: evaluation
	contract:  ["check-finite-projection", "evaluate-dispatch-guards", "recheck-before-mutation", "check-policy-membership", "reconstruct-proposal", "reconstruct-artifacts"]
	runtimePending: [
		"Compare Rust and Python projections with the reference and check for generated drift.",
		"Round-trip the Serde models and D-Bus messages against the declared signatures.",
		"Reject narrowing conversions, unrecognized IDs and requests with untrusted authority fields.",
		"Check caller, epoch and verified unlock again at execution.",
		"Read back focus and test ambiguous results without replay.",
		"Exercise native recovery and rollback inside a nested session.",
	]
	ifSteelEnabled: ["Round-trip supported Scheme types without erasing their distinctions.", "Reject cycles and stale handles and verify execution limits.", "Inject reload failures and confirm the last working policy survives."]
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
	owner:         *7 | #Identity
	target:        *42 | #Identity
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

// Independently state what was bound before observations can change.
_accepted: #Accepted & {ticket: 1, action_id: "focus_left", epoch: 10, owner: 7, target: 42}
_execution: {
	confirmed:   {change: {}, readback: "confirmed", want: "applied"}
	fullNow:     {change: {queueFull: true}, readback: "confirmed", want: "applied"}
	newSession:  {change: {epoch: 11, observedEpoch: 11}, readback: "confirmed", want: "denied"}
	newOwner:    {change: {owner: 8}, readback: "confirmed", want: "denied"}
	newTarget:   {change: {target: 43, eligible: true, sameOutput: true}, readback: "confirmed", want: "denied"}
	substituted: {change: {action: "focus_right"}, readback: "confirmed", want: "denied"}
	failure:     {change: {}, readback: "failed", want: "failed"}
	mismatch:    {change: {}, readback: "mismatch", want: "uncertain"}
	unknownRead: {change: {}, readback: "unknown", want: "uncertain"}
	for name, test in _cases if test.want == "deny" || test.want == "noop" {
		(name): {
			change:   test.change
			readback: "confirmed"
			if test.want == "deny" {want: "denied"}
			if test.want == "noop" {want: "noop"}
		}
	}
}

evaluation: {
	scope:   "synthetic-reference-only"
	mapping: _rows & _expected
	requests: {for name, test in _cases {
		(name): _sample & test.change
	}}
	cases: {for name, test in _cases {
		(name): test.want & _decide(requests[name])
	}}
	accepted: _accepted
	execution: {for name, test in _execution {
		(name): {
			request:  _sample & test.change
			readback: test.readback
			result: _complete(_accepted, request, test.readback) & {
				completion: outcome: test.want
				if test.want == "denied" || test.want == "noop" {attempts: 0}
				if test.want == "uncertain" {phase: "degraded"}
			}
		}
	}}
	liveGate: "deny" & _live(_sample)
	policy: {
		let snapshot = {epoch: 10, eligible: ["focus_left"]}
		eligible:   "candidate" & _policyCheck(snapshot, {action: "focus_left"}, snapshot, "adaptive")
		ineligible: "reject" & _policyCheck(snapshot, {action: "focus_down"}, snapshot, "adaptive")
		stale:      "reject" & _policyCheck(snapshot, {action: "focus_left"}, {epoch: 11, eligible: snapshot.eligible}, "adaptive")
		abstain:    "abstain" & _policyCheck(snapshot, {abstain: true}, snapshot, "adaptive")
	}
	policyParity: {
		let snapshot = {epoch: 10, eligible: ["focus_left", "focus_down"]}
		let expected = {action: "focus_left"}
		let alternate = {action: "focus_down"}
		deterministic:   "candidate" & _policyCheck(snapshot, expected, snapshot, expected)
		wrongResult:     "reject" & _policyCheck(snapshot, alternate, snapshot, expected)
		wrongAbstention: "reject" & _policyCheck(snapshot, {abstain: true}, snapshot, expected)
		adaptive:        "candidate" & _policyCheck(snapshot, alternate, snapshot, "adaptive")
		lostTarget:      "reject" & _policyCheck(snapshot, expected, {epoch: 10, eligible: []}, "adaptive")
	}
	counts: {mappings: len(mapping), dispatch: len(cases), execution: len(_execution), policyChecks: len(policy), parity: len(policyParity)}
}

// These references fail on unresolved ownership, invalid transitions or
// an exception to the separation between the observed and target stacks.
_integrity: {
	for i, edge in _delivery.edges {
		"edge_\(i)": {
			source:      _delivery.owners[edge.from]
			destination: _delivery.owners[edge.to]
			distinct:    true & (edge.from != edge.to)
		}
	}
	for phase, events in _control.transitions for event, target in events {
		"transition_\(phase)_\(event)": {
			from:     #Phase & phase
			to:       #Phase & target
			resolved: _control.transitions[target]
		}
	}
	for phase, events in _extensions.steel.reload for event, target in events {
		"reload_\(phase)_\(event)": _extensions.steel.reload[target]
	}
	profileCount:      1 & _baseline.controller.configOwners
	referenceGate:     "deny" & evaluation.liveGate
	preserveConsumers: false & _baseline.migration.removeExistingExtension
	allow:             [for row in _expected {row.id}] & _projections.bus.allow
}
