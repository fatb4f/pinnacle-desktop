@experiment(functions)

package modules

import model "example.org/desktop/.admin/contracts/template"

#Architecture: model.#Module & {
	packageName: "limit"
	modules: {
		"architecture.cue": [
			{name: "#Architecture", kind: "schema", doc: "Public registry for the limiter."},
			{name: "contract", kind: "value", doc: "Compiled limiter catalog."},
		]
		"step.cue": [
			{name: "#Level", kind: "schema", doc: "Integer output between zero and one hundred."},
			{name: "#StepFn", kind: "signature", doc: "Advance the output by one bounded control step."},
			{
				name:      "#Step"
				kind:      "function"
				signature: "#StepFn"
				promotion: {
					checks:        ["nominal", "lower", "upper"]
					maxAgeSeconds: 300
				}
				doc: "Saturate the sum of level and correction."
			},
		]
	}
}

contract: model.#Build(spec: #Architecture)
