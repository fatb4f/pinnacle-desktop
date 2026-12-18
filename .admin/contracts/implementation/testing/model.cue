package plan

proposal: fragments: "model": {
	"issue":  49
	"title":  "Reconstruct a portable test campaign"
	"source": ".admin/contracts/testing/modules/model.cue"
	"owns": [
		".admin/contracts/testing/modules/model.cue"
	]
	"obligation": "Compose the domains, scenarios, observations, replay rules and synthetic controls into the issue #6 testing plan."
	"reject":     "Reject incomplete scenario references and distinguish synthetic qualification from actual runtime evidence."
	"needs": [
		"evaluation"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"plan-completeness"
		]
	}
}
