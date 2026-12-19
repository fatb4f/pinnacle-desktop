@experiment(functions)

package plan

import model "example.org/desktop/.admin/contracts/implementation/schema"

proposal: model.#Proposal & {
	"topic":    "conformance"
	"umbrella": 1
	"milestone": {
		"number": 9
		"title":  "pinnacle-conformance"
	}
	"baseline": "ccd29a23527e430a113458097d4b8ffff33e18b1"
	"status":   "proposed-source"
	"main": {
		"issue":      67
		"title":      "Qualify Pinnacle decoder behavior with paired evidence"
		"source":     ".admin/contracts/conformance/main.cue"
		"obligation": "Define the boundary between representation, meaning, permitted effects, fault generation and independent qualification. Start with the internal focus event and preserve the existing worker, CI and testing authorities."
		"ci": {
			"profile": "offline"
			"checks": [
				"combined-conformance"
			]
		}
	}
	"order": [
		"compatibility",
		"semantics",
		"operations",
		"adversarial",
		"evidence",
	]
}

requests: model.#Requests(proposal)
