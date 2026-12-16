@experiment(functions)

package modules

import template "example.org/desktop/.admin/contracts/template"

#Architecture: template.#Module & {
	packageName: "testing"
	modules: {
		"architecture.cue": [
			{name: "#Architecture", kind: "schema", doc: "Registered fragments, exports and qualification policy."},
			{name: "contract", kind: "value", doc: "Public catalog and ownership index."},
		]
		"model.cue": [
			{name: "#Plan", kind: "schema", doc: "Complete reconstruction data for issue 6."},
			{name: "testing", kind: "value", doc: "Portable plan with finite domains and synthetic evidence."},
			{name: "proposal", kind: "value", doc: "Markdown rendered solely from the plan."},
		]
		"scenarios.cue": [
			{name: "#Invariant", kind: "schema", doc: "Stable identifiers for all critical scenario properties."},
		]
		"strategies.cue": [
			{name: "#AdvanceFn", kind: "signature", doc: "Signature of #Advance."},
			{name: "#Advance", kind: "function", signature: "#AdvanceFn", doc: "Apply one declared controller transition."},
			{name: "#AdmitFn", kind: "signature", doc: "Signature of #Admit."},
			{name: "#Admit", kind: "function", signature: "#AdmitFn", doc: "Evaluate ordered admission guards offline."},
			{name: "#RecheckFn", kind: "signature", doc: "Signature of #Recheck."},
			{name: "#Recheck", kind: "function", signature: "#RecheckFn", doc: "Revalidate a queued decision immediately before mutation."},
		]
		"observability.cue": [
			{name: "#Presentation", kind: "schema", doc: "Bounded buffer, frame and window observations."},
			{name: "#CompareFn", kind: "signature", doc: "Signature of #Compare."},
			{name: "#Compare", kind: "function", signature: "#CompareFn", doc: "Compare a controlled presentation stall with a healthy run."},
		]
		"findings.cue": [
			{name: "#Observation", kind: "schema", doc: "Expected-case selection, readback, capture and detector output."},
			{name: "#Finding", kind: "schema", doc: "Normalized failure identity and umbrella."},
			{name: "#Verdict", kind: "schema", doc: "Reference effect, disposition and routed findings."},
			{name: "#ClassifyFn", kind: "signature", doc: "Signature of #Classify."},
			{name: "#Classify", kind: "function", signature: "#ClassifyFn", promotion: _checks, doc: "Compare independent observations with the expected fault response."},
		]
		"replay.cue": [
			{name: "#Replay", kind: "schema", doc: "Sanitized minimized recipe with clean-state attempts."},
			{name: "#CandidatesFn", kind: "signature", doc: "Signature of #Candidates."},
			{name: "#Candidates", kind: "function", signature: "#CandidatesFn", doc: "Derive unique review candidates without publication."},
		]
		"coverage.cue": [
			{name: "#Samples", kind: "schema", doc: "One scope with coverage, safety and detection counts."},
			{name: "#Measurement", kind: "schema", doc: "Coverage gaps, hard requirements and calibration results."},
			{name: "#MeasureFn", kind: "signature", doc: "Signature of #Measure."},
			{name: "#Measure", kind: "function", signature: "#MeasureFn", doc: "Compute rates only for observed denominators."},
		]
		"qualification.cue": [
			{name: "#Qualification", kind: "schema", doc: "Trusted qualification input for the classifier."},
			{name: "#QualifyFn", kind: "signature", doc: "Signature of #Qualify."},
			{name: "#Qualify", kind: "function", signature: "#QualifyFn", doc: "Check fresh summaries through the existing template gate."},
		]
		"evaluation.cue": [
			{name: "evaluation", kind: "value", doc: "Synthetic reference cases with independent routing expectations."},
		]
		"render.cue": [
			{name: "#RenderFn", kind: "signature", doc: "Signature of #Render."},
			{name: "#Render", kind: "function", signature: "#RenderFn", doc: "Rebuild the proposal from portable JSON alone."},
		]
	}
}

contract: template.#Build(spec: #Architecture)
