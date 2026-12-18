@experiment(functions)

package plan

import model "example.org/desktop/.admin/contracts/implementation/schema"

proposal: model.#Proposal & {
	"topic":    "codex"
	"umbrella": 1
	"milestone": {
		"number": 8
		"title":  "codex-workers"
	}
	"baseline": "ccd29a23527e430a113458097d4b8ffff33e18b1"
	"status":   "proposed-source"
	"main": {
		"issue":      58
		"title":      "Specify and qualify multi-client Codex workers"
		"source":     ".admin/contracts/codex/main.cue"
		"obligation": "Define the shared contract for client identity, worker execution and independent roles. Preserve the existing owners for worktrees, plugin files, CI and evidence."
		"ci": {
			"profile": "offline"
			"checks": [
				"combined-worker-contract"
			]
		}
	}
	"order": [
		"domains",
		"plugin",
		"roles",
		"sdk",
		"handoff",
		"claims",
		"evidence",
		"adversarial",
	]
}

requests: model.#Requests(proposal)
