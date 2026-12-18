@experiment(functions)

package profiles

import (
	policy "example.org/desktop/.admin/contracts/ci"
	desktop "example.org/desktop/.admin/contracts/implementation/architecture:plan"
	registry "example.org/desktop/.admin/contracts/implementation/template:plan"
	verification "example.org/desktop/.admin/contracts/implementation/testing:plan"
	layout "example.org/desktop/.admin/contracts/implementation/tree:plan"
	lifecycle "example.org/desktop/.admin/contracts/implementation/worktrees:plan"
	automation "example.org/desktop/.admin/contracts/implementation/ci:plan"
	workers "example.org/desktop/.admin/contracts/implementation/codex:plan"
)

// Resolve each request from its owning implementation contract. Detect a
// dropped parent, wrong topic or mis-keyed unit before exporting a CI plan.
_requests: {
	architecture: desktop.requests
	template:     registry.requests
	testing:      verification.requests
	tree:         layout.requests
	worktrees:    lifecycle.requests
	ci:           automation.requests
	codex:        workers.requests
	[string]~(topicName,_): {
		main!:                 policy.#Request
		[string]~(unitName,_): policy.#Request & {topic: topicName, unit: unitName}
	}
}

// Plans are pending. This file never manufactures an observed span or receipt.
profiles: {
	for topicName, units in _requests {
		(topicName): {
			for unitName, request in units {
				(unitName): policy.#CIProfile(request)
			}
		}
	}
}
