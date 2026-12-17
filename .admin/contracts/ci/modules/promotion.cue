@experiment(functions)

package modules

import model "example.org/desktop/.admin/contracts/template"

_nanos: int & >0 & <=18446744073709551615
#Verdict: {
	subject!:              #Invocation
	gate!:                 model.#Verdict
	decision!:             "eligible" | "hold"
	advisory!:             true
	mergeAuthorized!:      false
	deploymentAuthorized!: false
}
#EvaluateFn: func(current: #Invocation, observation: #Observation, nowNs: _nanos) -> #Verdict
_evaluate: func(current: #Invocation, observation: #Observation, nowNs: _nanos) -> #Verdict: #Verdict & {
	let plan = #CIProfile(current.request)

	// Install the trusted plan on the registered function. The observation can
	// supply neither its own policy nor the binding against which it is tested.
	let policy = #Architecture & {
		modules: "promotion.cue": [_, _, {
			name:      "#Evaluate"
			promotion: {checks: plan.checks, maxAgeSeconds: plan.maxAgeSeconds}
		}]
	}
	let clock = nowNs
	subject: current
	gate: model.#Gate(policy, {
		target:   #Bind(current)
		measured: observation.measured
		nowNs:    clock
		spans:    observation.spans
	})
	decision:             gate.decision
	advisory:             true
	mergeAuthorized:      false
	deploymentAuthorized: false
}
#Evaluate: #EvaluateFn & _evaluate
