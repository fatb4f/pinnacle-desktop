@experiment(functions)

package modules

import "list"

// Planning is total for typed inputs. Invalid wire data is a hold at ingress.
#ClassifyDriftFn: func(r: #Request) -> string
_classify: func(r: #Request) -> string: {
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
