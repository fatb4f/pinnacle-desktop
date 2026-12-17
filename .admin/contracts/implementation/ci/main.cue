@experiment(functions)

package plan

import model "example.org/desktop/.admin/contracts/implementation/schema"

proposal: model.#Proposal & {
	"topic":    "ci"
	"umbrella": 1
	"milestone": {
		"number": 7
		"title":  "desktop-ci"
	}
	"baseline": "2889b2d50600e1c66e8e9e9b0c2f88b68cb98c67"
	"status":   "proposed-source"
	"main": {
		"issue":      18
		"title":      "CI profiles and verified build assets"
		"obligation": "Derive candidate-specific plans from each proposal and fragment. Distinguish fast offline checks, compositor compilation and nested runtime observations. Verify build inputs on every restore. Keep qualification advisory in line with #9."
		"source":     ".admin/contracts/ci/main.cue"
		"ci": {
			"profile": "offline"
			"checks": [
				"profile-conformance"
			]
		}
	}
	"order": [
		"qualification",
		"asset-cache",
	]
}

requests: model.#Requests(proposal)
