@experiment(functions)

package modules

import model "example.org/desktop/.admin/contracts/template"

#Architecture: model.#Module & {
	packageName: "integration"
	modules: {
		"architecture.cue": [
			{name: "#Architecture", kind: "schema", doc: "Public integration registry."},
			{name: "contract", kind: "value", doc: "Generated owner and export index."},
		]
		"topology.cue": [
			{name: "proposal", kind: "value", doc: "Workflow semantics and lifecycle."},
			{name: "#Proposal", kind: "schema", doc: "Ordered fragments with exclusive file ownership."},
			{name: "#PlanFn", kind: "signature", doc: "Project a proposal into branch and worktree routes."},
			{name: "#Plan", kind: "function", signature: "#PlanFn", doc: "Derive every fragment PR and the final squash PR."},
		]
		"promotion.cue": [
			{name: "#Review", kind: "schema", doc: "Trusted Git observations and template evidence."},
			{name: "#EvaluateFn", kind: "signature", doc: "Check a complete integration candidate."},
			{name: "#Evaluate", kind: "function", signature: "#EvaluateFn", doc: "Hold stale, incomplete or misrouted candidates.", promotion: {checks: ["routing", "ownership", "dependencies", "conformance"], maxAgeSeconds: 3600}},
		]
	}
}
contract: model.#Build(spec: #Architecture)
