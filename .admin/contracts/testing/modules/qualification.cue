@experiment(functions)

package modules

import (
	"encoding/json"
	template "example.org/desktop/.admin/contracts/template"
)

// The release job authenticates the observer and pins the measured inputs.
// The test runner cannot turn a replay receipt into a qualification review.
#Qualification: {
	stage!:  "qualification"
	source!: "trusted-job"
	review!: template.#Review & {target!: {packageName!: "testing", symbol!: "#Classify"}}
}

#QualifyFn: func(q: #Qualification) -> template.#Verdict
_qualify: func(q: #Qualification) -> template.#Verdict: {
	// Validate even when a consumer selects only the decision.
	if json.Validate(json.Marshal(q), #Qualification) {template.#Gate(spec: #Architecture, review: q.review)}
}
#Qualify: #QualifyFn & _qualify

_checks: {
	checks: ["controller-model", "projection-parity", "independent-readback", "signal-conformance",
		"detection", "replay", "candidate-safety", "coverage"]
	maxAgeSeconds: 300
}
