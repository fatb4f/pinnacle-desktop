@experiment(functions)

package plan

import model "example.org/desktop/.admin/contracts/implementation/schema"

proposal: model.#Proposal & {
	"topic":    "tree"
	"umbrella": 1
	"milestone": {
		"number": 5
		"title":  "repository-tree"
	}
	"baseline": "ccd29a23527e430a113458097d4b8ffff33e18b1"
	"status":   "merged-source"
	"main": {
		"issue":      20
		"title":      "Repository layout enforcement"
		"obligation": "Keep the repository navigable as a Python and Rust project. Constrain tracked roots and generated artifacts, and independently check the index and the filesystem."
		"source":     ".admin/contracts/tree/main.cue"
		"ci": {
			"profile": "offline"
			"checks": [
				"repository-layout"
			]
		}
	}
	"order": [
		"layout"
	]
}

requests: model.#Requests(proposal)
