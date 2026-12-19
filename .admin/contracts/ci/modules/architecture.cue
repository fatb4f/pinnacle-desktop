@experiment(functions)

package modules

import model "example.org/desktop/.admin/contracts/template"

#Architecture: model.#Module & {
	packageName: "ci"
	modules: {
		"architecture.cue": [
			{name: "#Architecture", kind: "schema", doc: "CI module registry for issue 9."},
			{name: "contract", kind: "value", doc: "Public symbols and their owners."},
		]
		"profile.cue": [
			{name: "#Request", kind: "schema", doc: "Trusted proposal or fragment check declaration."},
			{name: "#Plan", kind: "schema", doc: "Mandatory and owner-specific checks, pending execution."},
			{name: "#CIProfileFn", kind: "signature", doc: "Project a trusted check declaration."},
			{name: "#CIProfile", kind: "function", signature: "#CIProfileFn", doc: "Require baseline checks plus cumulative compositor and nested checks."},
		]
		"evidence.cue": [
			{name: "#Invocation", kind: "schema", doc: "Independently pinned Git candidate, inputs and run attempt."},
			{name: "#Observation", kind: "schema", doc: "Measurements and normalized spans from the independent observer."},
			{name: "#BindFn", kind: "signature", doc: "Create the pre-execution subject."},
			{name: "#Bind", kind: "function", signature: "#BindFn", doc: "Bind check spans to the entire plan, Git inputs and toolchain."},
		]
		"promotion.cue": [
			{name: "#Verdict", kind: "schema", doc: "Scoped qualification decision, without repository write authority."},
			{name: "#EvaluateFn", kind: "signature", doc: "Qualify normalized CI observations against a current invocation."},
			{name: "#Evaluate", kind: "function", signature: "#EvaluateFn", doc: "Apply the template gate against the resolved per-unit check set."},
		]
	}
}
contract: model.#Build(spec: #Architecture)
