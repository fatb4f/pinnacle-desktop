@experiment(functions)

package modules

import "list"

// Validate the complete scope before admitting any prefix. A grant can
// survive a partial execution, but cannot grow to cover newly missing links.
#ValidateAuthorizationFn: func(r: #Request) -> bool
_authorization: func(r: #Request) -> bool: {
	let missing = [for e in edges if !list.Contains(r.snapshot.forward, e) {e}]
	let valid = [for g in r.grants if g.source == r.trusted &&
		len(g.additions) > 0 && list.UniqueItems(g.additions) &&
		len([for e in g.additions if !list.Contains(edges, e) {e}]) == 0 &&
		len([for e in missing if !list.Contains(g.additions, e) {e}]) == 0 {true}]
	allowed: (len(r.grants) == 0 && len(missing) == 0) ||
		(len(r.grants) == 1 && len(valid) == 1)
}.allowed
#ValidateAuthorization: #ValidateAuthorizationFn & _authorization

// Planning is total for typed inputs. Invalid wire data is a hold at ingress.
_verdict:         "hold" | "pass" | "repair"
#ClassifyDriftFn: func(r: #Request) -> _verdict
_classify: func(r: #Request) -> _verdict: {
	let safe = #ValidateDiscovery(r) && #ValidateIdentity(r) && #ValidateGraph(r.snapshot) && #ValidateAuthorization(r)
	let missing = len(r.snapshot.forward) != len(edges)
	if !safe {result: "hold"}
	if safe && !missing {result: "pass"}
	if safe && missing {result: "repair"}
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
		current.trusted == prior.trusted && current.grants == prior.grants &&
		next.verdict != "hold" && next.changes == tail
}.valid
#CheckProgress: #CheckProgressFn & _progress
