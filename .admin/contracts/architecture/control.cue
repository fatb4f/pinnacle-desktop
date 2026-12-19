@experiment(functions)

package architecture

import "list"

#Phase: "disconnected" | "connecting" | "registering" | "ready" | "degraded" | "stopping"

// Internal generation tokens identify one service owner and one window
// lifetime. Neither a reusable window ID nor a wire argument is a token.
#Identity: uint64 & >0
#Request: {
	action:        string
	owner:         #Identity
	target:        #Identity
	phase:         #Phase
	lock:          "locked" | "unlocked" | "unknown"
	epoch:         uint64
	observedEpoch: uint64
	authorized:    bool
	fresh:         bool
	sameOutput:    bool
	eligible:      bool
	queueFull:     bool
}
#Decision: "deny" | "noop" | "busy" | "enqueue"

// Ordered rejection rules are data so export preserves the decision logic.
// Each entry names a typed fact or a comparison evaluated below.
#Check: "authorized" | "ready" | "unlocked" | "fresh" | "currentEpoch" |
	"allowed" | "eligible" | "sameOutput" | "capacity"
#Guard: {check: #Check, onFailure: "deny" | "noop" | "busy", condition: #Text}
_guards: [
	{check: "authorized", onFailure: "deny", condition: "Rust verifies caller and session authorization."},
	{check: "ready", onFailure: "deny", condition: "The controller is ready."},
	{check: "unlocked", onFailure: "deny", condition: "An independent observation confirms unlock. Unknown fails closed."},
	{check: "fresh", onFailure: "deny", condition: "The observation is fresh."},
	{check: "currentEpoch", onFailure: "deny", condition: "The observed epoch equals the controller epoch."},
	{check: "allowed", onFailure: "deny", condition: "The action ID belongs to the generated allowlist."},
	{check: "eligible", onFailure: "noop", condition: "An eligible target still exists."},
	{check: "sameOutput", onFailure: "noop", condition: "The target is on the current output."},
	{check: "capacity", onFailure: "busy", condition: "The bounded queue has space at admission."},
]
_check: func(r: #Request, admission: bool) -> #Decision: {
	let facts = {
		authorized:   r.authorized
		ready:        r.phase == "ready"
		unlocked:     r.lock == "unlocked"
		fresh:        r.fresh
		currentEpoch: r.epoch == r.observedEpoch
		allowed:      list.Contains(_ids, r.action)
		eligible:     r.eligible
		sameOutput:   r.sameOutput
		capacity:     !admission || !r.queueFull
	}
	let failed = [for g in _guards if !facts[g.check] {g.onFailure}]
	if len(failed) > 0 {failed[0]}
	if len(failed) == 0 {"enqueue"}
}

#Decide: func(r: #Request) -> #Decision
_decide: #Decide & (func(r: #Request) -> #Decision: _check(r, true))

// These values belong to the controller. They never come from the wire DTO.
#Accepted: {ticket: #Ticket, action_id: #ActionID, epoch: uint64, owner: #Identity, target: #Identity}
#Readback: "confirmed" | "failed" | "mismatch" | "unknown"
#Result: {
	completion: #Completion
	attempts:   0 | 1
	phase:      #Phase
	replay:     false
}
#Complete: func(q: #Accepted, r: #Request, readback: #Readback) -> #Result
_complete: #Complete & (func(q: #Accepted, r: #Request, readback: #Readback) -> #Result: {
	let decision = _check(r, false)
	let reject = q.owner != r.owner || q.epoch != r.epoch || q.target != r.target ||
		q.action_id != r.action || decision == "deny"
	completion: {ticket: q.ticket, action_id: q.action_id}
	if reject || decision == "noop" {
		attempts: 0
		phase:    r.phase
		if reject {completion: outcome: "denied"}
		if !reject {completion: outcome: "noop"}
	}
	if !reject && decision == "enqueue" {
		attempts: 1
		if readback == "confirmed" {phase: r.phase, completion: outcome: "applied"}
		if readback == "failed" {phase: r.phase, completion: outcome: "failed"}
		if readback == "mismatch" || readback == "unknown" {
			phase: _control.transitions.ready.uncertain
			completion: outcome: "uncertain"
		}
	}
})

#Control: {
	tickets: {first: 1, last: 18446744073709551615, perOwner: true, wrap: false, exhausted: "busy"}
	admission: {
		rules:          _guards & [...#Guard]
		semantics:      "The first failed check determines the result. If every check passes, enqueue one request."
		source:         "The caller supplies only action_id. Rust supplies all trusted facts."
		precondition:   "Live dispatch requires qualified lock observation. Simulations supply hypothetical observations."
		enabled:        liveDispatchEnabled
		disabledResult: "deny"
		receipt:        "Only enqueue returns a ticket. A pre-admission rejection has no ticket."
	}
	execution: [
		"Before applying a queued action, recheck authority, phase, unlock, freshness, epoch, ID and target. Queue capacity applies only at admission.",
		"Return denied if authority or state changed, or noop if the eligible target disappeared. Never substitute a different action.",
		"Apply at most one focus change through Pinnacle. Read back focus before reporting applied. A definite error is failed.",
		"If the outcome is uncertain, enter degraded, discard stale observations and reconcile in a new epoch without replay.",
		"Report the terminal outcome with the original ticket and action ID. Observations cannot trigger a repeat action.",
	]
	initial: "disconnected"
	transitions: {
		disconnected: {connect: "connecting"}
		connecting:   {connected: "registering", failure: "degraded", stop: "stopping"}
		registering:  {verified: "ready", failure: "degraded", stop: "stopping"}
		ready:        {uncertain: "degraded", failure: "degraded", stop: "stopping"}
		degraded:     {newEpoch: "connecting", stop: "stopping"}
		stopping:     {stopped: "disconnected"}
	}
	facts:  "controller-observations"
	guard:  "before-queue-and-before-mutation"
	worker: {serialized: true, bounded: true, overflow: "busy"}
	feedback: {
		requestedIsConfirmed:    false
		readback:                true
		onUncertain:             "degraded"
		replayAmbiguousMutation: false
		discardOldEpoch:         true
		maxActionsPerDecision:   1
		selfTriggeredFeedback:   false
	}
	outcomes:                 ["applied", "noop", "denied", "failed", "uncertain"]
	requireVerifiedUnlock:    true
	lockObservationQualified: false
	liveDispatchEnabled:      false & lockObservationQualified
}
_control: #Control

// Qualification is a separate precondition on the synthetic reference model.
_live: func(r: #Request) -> #Decision: {
	if !_control.liveDispatchEnabled {_control.admission.disabledResult}
	if _control.liveDispatchEnabled {_decide(r)}
}
