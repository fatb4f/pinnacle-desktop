@experiment(functions)

package modules

import (
	"list"
	model "example.org/desktop/.admin/contracts/template"
)

_sha:    string & =~"^[0-9a-f]{40}$" & !~"^0+$"
_digest: string & =~"^sha256:[0-9a-f]{64}$"
_pr: {
	number!:   int & >0
	head!:     string
	base!:     string
	revision!: _sha
	reviewed!: _sha
	blockers!: uint
	approved!: bool
}
#Review: {
	final!:           _pr & {merge!: "squash" | "merge" | "rebase"}
	tested!:          _sha
	runtimeVerified!: bool
	evidence!:        model.#Review
	fragments!: [...(_pr & {
		name!:         _name
		integrated!:   bool
		changed!:      [_path, ..._path]
		current!:      _digest
		verified!:     _digest
		dependencies!: {[_name]: _digest}
		checksPassed!: bool
		receipt!:      _digest
	})]
}
_result:     {plan: _routes, evidence: model.#Verdict, reasons: [...string], decision: "eligible" | "hold"}
#EvaluateFn: func(p: #Proposal, r: #Review) -> _result
_evaluate: func(p: #Proposal, r: #Review) -> _result: {
	plan:     #Plan(p)
	evidence: model.#Gate(#Architecture, r.evidence)
	let finalPR = r.final
	let names = [for f in r.fragments {f.name}]
	let expected = [for f in plan.fragments {f.name}]
	reasons: [
		if names != expected {"fragment-inventory"},
		if !list.UniqueItems([finalPR.number, for f in r.fragments {f.number}]) {"duplicate-pr"},
		if finalPR.head != plan.integration.head || finalPR.base != "main" || finalPR.merge != "squash" {"final-route"},
		if r.tested != finalPR.revision {"stale-test"},
		if p.target == "runtime" && !r.runtimeVerified {"runtime-pending"},
		if evidence.decision != "eligible" || r.evidence.target.symbol != "#Evaluate" {"otel"},
		for pr in [finalPR, for f in r.fragments {f}] if !pr.approved || pr.blockers > 0 || pr.revision != pr.reviewed {"review:\(pr.number)"},
		for f in plan.fragments for obs in r.fragments if f.name == obs.name if obs.head != f.head || obs.base != f.base {"route:\(f.name)"},
		for f in plan.fragments for obs in r.fragments if f.name == obs.name if !obs.integrated || !obs.checksPassed {"pending:\(f.name)"},
		for f in plan.fragments for obs in r.fragments if f.name == obs.name if obs.current != obs.verified {"stale:\(f.name)"},
		for f in plan.fragments for obs in r.fragments if f.name == obs.name for path in obs.changed if !list.Contains(f.paths, path) {"ownership:\(f.name):\(path)"},
		for f in plan.fragments for obs in r.fragments if f.name == obs.name if len(obs.dependencies) != len(f.needs) {"dependency-count:\(f.name)"},
		for f in plan.fragments for obs in r.fragments if f.name == obs.name for dep in f.needs for upstream in r.fragments if upstream.name == dep if obs.dependencies[dep] == _|_ {"missing:\(f.name):\(dep)"},
		for f in plan.fragments for obs in r.fragments if f.name == obs.name for dep in f.needs for upstream in r.fragments if upstream.name == dep if obs.dependencies[dep] != _|_ if obs.dependencies[dep] != upstream.current {"stale:\(f.name):\(dep)"},
	]
	if len(reasons) == 0 {decision: "eligible"}
	if len(reasons) > 0 {decision: "hold"}
}
#Evaluate: #EvaluateFn & _evaluate
