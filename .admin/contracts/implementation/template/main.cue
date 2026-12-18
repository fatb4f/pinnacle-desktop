@experiment(functions)

package plan

import model "example.org/desktop/.admin/contracts/implementation/schema"

proposal: model.#Proposal & {
	"topic":    "template"
	"umbrella": 1
	"milestone": {
		"number": 3
		"title":  "cue-template"
	}
	"baseline": "ccd29a23527e430a113458097d4b8ffff33e18b1"
	"status":   "merged-source"
	"main": {
		"issue":      19
		"title":      "CUE function modules and evidence"
		"obligation": "Use a v0.18 registry as the source of exported schemas, signatures and functions. Regenerate main.cue, reconstruct ownership and bind verification to the exact contract, artifact and run."
		"source":     ".admin/contracts/template/main.cue"
		"ci": {
			"profile": "offline"
			"checks": [
				"module-roundtrip"
			]
		}
	}
	"order": [
		"model",
		"build",
		"architecture",
		"resolve",
		"evidence",
		"promotion",
	]
}

requests: model.#Requests(proposal)
