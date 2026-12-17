@experiment(functions)

package plan

import model "example.org/desktop/.admin/contracts/implementation/schema"

proposal: model.#Proposal & {
	"topic":    "testing"
	"umbrella": 4
	"milestone": {
		"number": 4
		"title":  "otel-testing"
	}
	"baseline": "ccd29a23527e430a113458097d4b8ffff33e18b1"
	"status":   "merged-source"
	"main": {
		"issue":      6
		"title":      "OTel testing and reproducible findings"
		"obligation": "Compare independently observed results to expected fault responses. Require deterministic replay, valid coverage and fresh evidence before qualification. Link observability gaps to #4 and evidenced product failures to #5."
		"source":     ".admin/contracts/testing/main.cue"
		"ci": {
			"profile": "offline"
			"checks": [
				"fault-campaign"
			]
		}
	}
	"order": [
		"architecture",
		"scenarios",
		"strategies",
		"observability",
		"findings",
		"replay",
		"coverage",
		"qualification",
		"evaluation",
		"model",
		"render",
	]
}

requests: model.#Requests(proposal)
