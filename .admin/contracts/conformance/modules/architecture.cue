@experiment(functions)

package modules

import model "example.org/desktop/.admin/contracts/template"

#Architecture: model.#Module & {
	packageName: "conformance"
	modules: {
		"architecture.cue": [
			{name: "#Architecture", kind: "schema", doc: "Contract families and public owners."},
			{name: "contract", kind: "value", doc: "Data-only catalog for projections."},
		]
		"compatibility.cue": [
			{name: "#Event", kind: "schema", doc: "Application signal restricted to the focus case."},
			{name: "#Binding", kind: "schema", doc: "Candidate, API, dependency closure and invocation identity."},
			{name: "boundaries", kind: "value", doc: "Representation and adapter responsibilities."},
		]
		"semantics.cue": [
			{name: "#Meaning", kind: "schema", doc: "Range result independent of a decoder."},
			{name: "#InterpretFn", kind: "signature", doc: "Classify a mathematical integer."},
			{name: "#Interpret", kind: "function", signature: "#InterpretFn", doc: "Check the unsigned 32-bit domain."},
		]
		"operations.cue": [
			{name: "#Expectation", kind: "schema", doc: "Expected decision and effect budget."},
			{name: "#ExpectFn", kind: "signature", doc: "Plan a decoder observation."},
			{name: "#Expect", kind: "function", signature: "#ExpectFn", doc: "Prohibit dispatch in an isolated decoder."},
		]
		"adversarial.cue": [
			{name: "#AtLimit", kind: "schema", doc: "Only admissible starting state for this mutation."},
			{name: "#Overflow", kind: "schema", doc: "One beyond the largest uint32."},
			{name: "#OverflowOfFn", kind: "signature", doc: "Transform an exact limit into a typed violation."},
			{name: "#OverflowOf", kind: "function", signature: "#OverflowOfFn", doc: "Increment only window_id."},
			{name: "pair", kind: "value", doc: "Paired decoder inputs before Rust type construction."},
		]
		"evidence.cue": [
			{name: "requirements", kind: "value", doc: "Required evidence by stage."},
			{name: "#Observation", kind: "schema", doc: "Independent decoder readback and channel assessments."},
			{name: "#Review", kind: "schema", doc: "Pinned target, review window and normalized observations."},
			{name: "#Verdict", kind: "schema", doc: "Separate behavior and telemetry results with a mandatory hold."},
			{name: "#EvaluateFn", kind: "signature", doc: "Assess an authenticated review."},
			{name: "#Evaluate", kind: "function", signature: "#EvaluateFn", promotion: _policy, doc: "Check binding before interpreting the evidence."},
		]
	}
}

contract: model.#Build(spec: #Architecture)
