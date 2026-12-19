@experiment(functions)

package modules

import model "example.org/desktop/.admin/contracts/template"

#Architecture: model.#Module & {
	packageName: "codex"
	modules: {
		"architecture.cue": [
			{name: "#Architecture", kind: "schema", doc: "Proposed multi-client worker interface."},
			{name: "contract", kind: "value", doc: "Public declarations and owners."},
		]
		"domains.cue": [
			{name: "#Route", kind: "schema", doc: "Select a client, controller and execution domain independently."},
			{name: "workers", kind: "value", doc: "Execution locations and Android support."},
		]
		"plugin.cue": [{name: "#Plugin", kind: "schema", doc: "Require a separately provisioned Host plugin."}]
		"roles.cue": [
			{name: "stages", kind: "value", doc: "Ordered role boundaries and check ownership."},
			{name: "#Observation", kind: "schema", doc: "One normalized span with pseudonymous attribution."},
		]
		"sdk.cue": [{name: "#SDK", kind: "schema", doc: "Constrain the isolated Python review transport."}]
		"handoff.cue": [
			{name: "#Handoff", kind: "schema", doc: "Bind the Git candidate, recovery reference and measured inputs."},
			{name: "#TargetFn", kind: "signature", doc: "Map a reviewed handoff to a template binding."},
			{name: "#Target", kind: "function", signature: "#TargetFn", doc: "Derive an attempt-specific evidence target."},
		]
		"claims.cue": [{name: "#Claim", kind: "schema", doc: "Shared durable claim and recovery state."}]
		"evidence.cue": [
			{name: "#Cycle", kind: "schema", doc: "Compare the plan, independent readback, claim and evidence."},
			{name: "#Verdict", kind: "schema", doc: "Offline coverage with no production authority."},
			{name: "#EvaluateFn", kind: "signature", doc: "Evaluate one worker cycle."},
			{name: "#Evaluate", kind: "function", signature: "#EvaluateFn", promotion: _checks, doc: "Check seven attributed observations and hold on uncertainty."},
		]
	}
}

contract: model.#Build(spec: #Architecture)
