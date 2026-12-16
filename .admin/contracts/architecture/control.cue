@experiment(functions)

package architecture

import "list"

#Phase: "disconnected" | "connecting" | "registering" | "ready" | "degraded" | "stopping"
#Request: {
	action:        string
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

// Reference function only. Rust obtains trusted facts and rechecks them
// just before mutation. IPC callers supply only an action ID.
#Decide: func(r: #Request) -> #Decision
_decide: #Decide & (func(r: #Request) -> #Decision: {
	let permitted = r.authorized && r.phase == "ready" && r.lock == "unlocked" &&
		r.fresh && r.epoch == r.observedEpoch && list.Contains(_ids, r.action)
	let target = r.eligible && r.sameOutput
	if !permitted {"deny"}
	if permitted && !target {"noop"}
	if permitted && target && r.queueFull {"busy"}
	if permitted && target && !r.queueFull {"enqueue"}
})

#Control: {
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
	liveDispatchEnabled:      false
}
_control: #Control
