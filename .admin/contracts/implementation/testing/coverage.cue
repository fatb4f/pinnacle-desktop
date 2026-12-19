package plan

proposal: fragments: "coverage": {
	"issue":  46
	"title":  "Measure coverage only over observed trials"
	"source": ".admin/contracts/testing/modules/coverage.cue"
	"owns": [
		".admin/contracts/testing/modules/coverage.cue"
	]
	"obligation": "Compute scoped coverage, detection and safety counts from independently measured samples."
	"reject":     "Keep zero denominators unknown and fail hard safety violations even when aggregate detection looks good."
	"needs": [
		"scenarios"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"denominator-safety"
		]
	}
}
