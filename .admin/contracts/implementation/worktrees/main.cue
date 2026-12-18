@experiment(functions)

package plan

import model "example.org/desktop/.admin/contracts/implementation/schema"

proposal: model.#Proposal & {
	"topic":    "worktrees"
	"umbrella": 1
	"milestone": {
		"number": 6
		"title":  "worktree-lifecycle"
	}
	"baseline": "ccd29a23527e430a113458097d4b8ffff33e18b1"
	"status":   "merged-source"
	"main": {
		"issue":      21
		"title":      "Named checkout lifecycle and instructions"
		"obligation": "Keep one integration checkout per topic and one isolated test checkout at an exact revision. Preserve local work on ambiguous retirement. Coordinate the existing changes in #8 under #9 without duplicating that PR."
		"source":     ".admin/contracts/worktrees/main.cue"
		"ci": {
			"profile": "offline"
			"checks": [
				"checkout-isolation"
			]
		}
	}
	"order": [
		"lifecycle",
		"instructions",
	]
}

requests: model.#Requests(proposal)
