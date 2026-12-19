package plan

proposal: fragments: "promotion": {
	"issue":  39
	"title":  "Require exact and fresh check coverage"
	"source": ".admin/contracts/template/modules/promotion.cue"
	"owns": [
		".admin/contracts/template/modules/promotion.cue"
	]
	"obligation": "Apply the template gate to all declared checks with an independently supplied target and time."
	"reject":     "Hold for missing, duplicate, expired, future or failing observations. Verify the known passing control separately."
	"needs": [
		"evidence",
		"resolve",
		"architecture",
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"gate-negatives"
		]
	}
}
