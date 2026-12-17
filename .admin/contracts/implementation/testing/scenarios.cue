package plan

proposal: fragments: "scenarios": {
	"issue":  41
	"title":  "Preserve the invariant and fault matrix"
	"source": ".admin/contracts/testing/modules/scenarios.cue"
	"owns": [
		".admin/contracts/testing/modules/scenarios.cue"
	]
	"obligation": "Enumerate controller, transport and observation invariants with independent expected outcomes for every injected fault."
	"reject":     "Reject an uncovered fault or duplicate invariant. Preserve expected denials and no-ops as legitimate results."
	"needs": [
		"architecture"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"invariant-coverage"
		]
	}
}
