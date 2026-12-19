package plan

proposal: fragments: "qualification": {
	"issue":  47
	"title":  "Qualify the classifier with the template gate"
	"source": ".admin/contracts/testing/modules/qualification.cue"
	"owns": [
		".admin/contracts/testing/modules/qualification.cue"
	]
	"obligation": "Bind fresh classifier observations to the measured artifact and policy using the shared gate."
	"reject":     "Hold for a stale summary, an incomplete set of checks or evidence from a different artifact."
	"needs": [
		"findings",
		"coverage",
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"classifier-gate"
		]
	}
}
