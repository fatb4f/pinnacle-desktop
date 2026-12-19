package plan

proposal: fragments: "adversarial": {
	"issue":      66
	"title":      "Defer the multi-client adversarial qualification playbook"
	"source":     ".admin/contracts/codex/modules/adversarial.cue"
	"obligation": "Reserve the worker qualification obligation under the existing testing methodology in #6. Defer playbook definition and execution to a separate reviewed change."
	"ci": {
		"profile": "offline"
		"checks": [
			"deferred-adversarial-qualification"
		]
	}
	"owns": [
		".admin/contracts/codex/modules/adversarial.cue"
	]
	"reject": "Keep the obligation pending. This tracking issue supplies no scenarios, harness, test results or promotion credit."
	"needs": [
		"evidence"
	]
}
