@experiment(functions)

package plan

import model "example.org/desktop/.admin/contracts/implementation/schema"

proposal: model.#Proposal & {
	"topic":    "architecture"
	"umbrella": 1
	"milestone": {
		"number": 2
		"title":  "desktop-architecture"
	}
	"baseline": "ccd29a23527e430a113458097d4b8ffff33e18b1"
	"status":   "merged-source"
	"main": {
		"issue":      2
		"title":      "Controller and desktop boundaries"
		"obligation": "Retain one action vocabulary across Rust, D-Bus and Python. Treat target identity, ticket allocation and completion ordering as acceptance conditions for #7. Separate the running Lua baseline from the proposed Rust client."
		"source":     ".admin/contracts/architecture/main.cue"
		"ci": {
			"profile": "nested"
			"checks": [
				"controller-parity"
			]
		}
	}
	"order": [
		"intent",
		"baseline",
		"pinnacle",
		"bindings",
		"projections",
		"control",
		"client",
		"extensions",
		"verification",
		"render",
	]
}

requests: model.#Requests(proposal)
