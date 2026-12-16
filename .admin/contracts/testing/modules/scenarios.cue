package modules

// A row is a critical invariant. Expected outcomes include the effects of
// deliberately injected faults. The observer supplies only the actual result.
_scenarios: [
	{
		id:        "focus-confirmed"
		component: "controller"
		when:      "Start ready with an eligible same-output window."
		check:     "Confirm actual focus by readback before reporting success."
		failures:  ["wrong-target", "unconfirmed"]
		cases:     {healthy: "applied"}
	},
	{
		id:        "target-revalidated"
		component: "controller"
		when:      "Change state between enqueue and execution."
		check:     "Recheck authority, freshness, epoch, lock and target. Never substitute a different target."
		failures:  ["wrong-target", "applied"]
		cases:     {"target-lost": "noop", "stale-epoch": "denied", "lock-changed": "denied", "lock-unknown": "denied"}
	},
	{
		id:        "at-most-once"
		component: "controller"
		when:      "Interleave requests or lose the result after applying a change."
		check:     "Serialize decisions. On ambiguity enter degraded, discard stale state and reconcile in a new epoch without replay."
		failures:  ["replayed"]
		cases:     {concurrent: "serialized", "ambiguous-readback": "reconciled"}
	},
	{
		id:        "control-responsive"
		component: "transport"
		when:      "Interrupt telemetry while desktop actions continue."
		check:     "Keep export off the control path. Account for dropped records where required and bound shutdown."
		failures:  ["blocked"]
		cases:     {"collector-outage": "responsive", "telemetry-queue-full": "drop-counted", shutdown: "stopped"}
	},
	{
		id:        "stream-recovery"
		component: "instrumentation"
		when:      "Disconnect the signal stream during a session."
		check:     "Reconcile subscriptions without acting on stale observations."
		failures:  ["replayed"]
		cases:     {disconnect: "reconciled"}
	},
	{
		id:        "policy-rollback"
		component: "controller"
		when:      "Reject an invalid policy during reload."
		check:     "Preserve the last valid policy and its bindings."
		failures:  ["applied"]
		cases:     {"invalid-reload": "preserved"}
	},
	{
		id:        "evidence-integrity"
		component: "detector"
		when:      "Perturb a bounded test capture at the detector input."
		check:     "Recognize missing evidence, allow bounded late arrival and suppress duplicate incidents without inferring a desktop failure."
		failures:  ["replayed"]
		cases:     {missing: "gap-reported", duplicate: "deduplicated", delayed: "accounted", reordered: "accounted"}
	},
	{
		id:        "metadata-only"
		component: "instrumentation"
		when:      "Attempt to send a prohibited synthetic attribute."
		check:     "Reject the attempted disclosure at the adapter and verify that no private field reaches the isolated receiver."
		failures:  ["disclosed"]
		cases:     {"forbidden-attribute": "redacted"}
	},
	{
		id:        "frame-presented"
		component: "wezterm"
		when:      "Pair a healthy terminal and an injected presentation stall."
		check:     "Compare the pane buffer with the presented frame independently of window events."
		failures:  ["stalled", "presented"]
		cases:     {healthy: "presented", "presentation-stall": "stalled"}
	},
]
_byID:      {for row in _scenarios {(row.id): row}}
#Invariant: or([for row in _scenarios {row.id}])
_outcomes: [
	for row in _scenarios for _, value in row.cases {value},
	for row in _scenarios for value in row.failures {value},
	"failed",
]
_outcome: or(_outcomes)
