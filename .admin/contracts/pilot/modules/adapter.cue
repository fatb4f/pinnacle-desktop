@experiment(functions)

package modules

import "list"

// Planning is total for typed inputs. Invalid wire data is a hold at ingress.
_verdict:         "hold" | "pass" | "repair"
#ClassifyDriftFn: func(r: #Request) -> _verdict
_classify: func(r: #Request) -> _verdict: {
	let safe = #ValidateDiscovery(r) && #ValidateIdentity(r) && #ValidateGraph(r.snapshot)
	let missing = len(r.snapshot.forward) != len(edges)
	if !safe || (missing && !r.authorized) {result: "hold"}
	if safe && !missing {result: "pass"}
	if safe && missing && r.authorized {result: "repair"}
}.result
#ClassifyDrift: #ClassifyDriftFn & _classify

#PlanReconciliationFn: func(r: #Request) -> #Plan
_plan: func(r: #Request) -> #Plan: {
	verdict: #ClassifyDrift(r)
	changes: [for e in edges if verdict == "repair" && !list.Contains(r.snapshot.forward, e) {e}]
}
#PlanReconciliation: #PlanReconciliationFn & _plan

// Exact equality includes both directions, provider revision, conversation
// pins and operator authority. Never execute a submitted plan on its own.
#CheckPreconditionsFn: func(prior: #Request, current: #Request, proposed: #Plan) -> bool
_check:                func(prior: #Request, current: #Request, proposed: #Plan) -> bool: prior == current && proposed.verdict == "repair" && proposed == #PlanReconciliation(current)
#CheckPreconditions:   #CheckPreconditionsFn & _check

// An acknowledged write is still pending until a fresh, independently
// observed graph leaves exactly the authorized tail. A timeout retires the
// entire plan. Recovery always starts again at discovery.
#CheckProgressFn: func(prior: #Request, current: #Request, proposed: #Plan) -> bool
_progress: func(prior: #Request, current: #Request, proposed: #Plan) -> bool: {
	let next = #PlanReconciliation(current)
	let tail = [for i, change in proposed.changes if i > 0 {change}]
	valid: #CheckPreconditions(prior, prior, proposed) &&
		current.trusted == prior.trusted && current.authorized == prior.authorized &&
		next.verdict != "hold" && next.changes == tail
}.valid
#CheckProgress: #CheckProgressFn & _progress
