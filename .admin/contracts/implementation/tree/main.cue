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
	"baseline": "2889b2d50600e1c66e8e9e9b0c2f88b68cb98c67"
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
