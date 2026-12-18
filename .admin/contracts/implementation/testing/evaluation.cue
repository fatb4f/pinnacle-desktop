package plan

proposal: fragments: "evaluation": {
	"issue":  48
	"title":  "Check independent expected responses"
	"source": ".admin/contracts/testing/modules/evaluation.cue"
	"owns": [
		".admin/contracts/testing/modules/evaluation.cue"
	]
	"obligation": "Compare deterministic healthy, injected and diagnostic cases to an independently declared oracle."
	"reject":     "Introduce a deliberately wrong detector result and verify that the expected disposition changes."
	"needs": [
		"strategies",
		"replay",
		"qualification",
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"independent-oracle"
		]
	}
}
