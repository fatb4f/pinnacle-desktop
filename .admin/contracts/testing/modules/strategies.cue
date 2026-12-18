@experiment(functions)

package modules

import (
	"list"
	"math/bits"
	arch "example.org/desktop/.admin/contracts/architecture"
)

// Project the reference controller into a finite generator. The size and
// expected distribution are checked independently in check_controller.py.
let controller = arch.architecture.control
_strategy: {
	liveDispatchEnabled: false & controller.liveDispatchEnabled
	initial:             controller.initial
	transitions:         controller.transitions
	phases:              list.SortStrings([for phase, _ in transitions {phase}])
	locks:               ["locked", "unlocked", "unknown"]
	allow:               arch.architecture.projections.bus.allow
	actions:             list.Concat([allow, ["Quit", "unknown"]])
	booleans:            ["authorized", "fresh", "currentEpoch", "eligible", "sameOutput", "queueFull"]
	rules:               controller.admission.rules
	execution:           controller.execution
	sampling:            "Enumerate all representative requests. Then generate admitted sequences deliberately and inject changes between admission and mutation. Uniform sampling reaches the queue in only four cases."
	counts: {
		total: len(actions) * len(phases) * len(locks) * bits.Lsh(1, len(booleans))
		// Once the denial guards pass, only eligibility, output and capacity vary.
		let permitted = len(allow) * 8
		deny:    total - permitted
		noop:    permitted - busy - enqueue
		busy:    len(allow)
		enqueue: len(allow)
	}
}

#AdmitFn: func(r: arch.#Request) -> arch.#Decision

// Only synthetic requests enter this function. Preserve the controller's
// guard order even for simultaneous violations.
_admit: func(r: arch.#Request) -> arch.#Decision: _decisions(r)[0]

_decisions: func(r: arch.#Request) -> [string, ...string]: {
	let facts = {
		authorized:   r.authorized
		ready:        r.phase == "ready"
		unlocked:     r.lock == "unlocked"
		fresh:        r.fresh
		currentEpoch: r.epoch == r.observedEpoch
		allowed:      list.Contains(_strategy.allow, r.action)
		eligible:     r.eligible
		sameOutput:   r.sameOutput
		capacity:     !r.queueFull
	}
	[for rule in _strategy.rules if !facts[rule.check] {rule.onFailure}, "enqueue"]
}

#Admit: #AdmitFn & _admit

#RecheckFn: func(queued: arch.#Request, now: arch.#Request, sameTarget: bool) -> "denied" | "noop" | "attempt"

// Capacity cannot invalidate an accepted ticket. An attempt still requires
// independent readback before the controller can report an applied action.
_recheck: func(queued: arch.#Request, now: arch.#Request, sameTarget: bool) -> "denied" | "noop" | "attempt": {
	let invalid = #Admit(queued) != "enqueue" || queued.epoch != now.epoch || queued.action != now.action
	if invalid {"denied"}
	if !invalid {
		let allowed = {"true": "attempt", "false": "noop"}["\(sameTarget)"]
		let decisions = {deny: "denied", noop: "noop", busy: allowed, enqueue: allowed}
		decisions[#Admit(now)]
	}
}

#Recheck: #RecheckFn & _recheck

// Undefined phase/event pairs are invalid inputs, never implicit self-loops.
#AdvanceFn: func(phase: arch.#Phase, event: string) -> arch.#Phase
_advance:   func(phase: arch.#Phase, event: string) -> arch.#Phase: _strategy.transitions[phase][event]
#Advance:   #AdvanceFn & _advance
