package modules

import (
	"list"
	model "example.org/desktop/.admin/contracts/template"
)

stages: [
	{role: "pinnacle_implementer", access: "locked-fragment", checks: ["implementation"]},
	{role: "pinnacle_verifier", access: "read-only-test", checks: ["verification", "plugin", "subagent", "sdk"]},
	{role: "pinnacle_reviewer", access: "read-only-test", checks: ["review"]},
	{role: "pinnacle_integrator", access: "read-only-combined", checks: ["integration"]},
]

_checks: {
	checks:        list.Concat([[for s in stages {s.checks[0]}], [for s in stages for i, k in s.checks if i > 0 {k}]])
	maxAgeSeconds: 300
}

#Observation: {
	span!:        model.#SpanEvidence
	actorDigest!: _digest
	role!:        or([for s in stages {s.role}])
	route!:       #Route
}
