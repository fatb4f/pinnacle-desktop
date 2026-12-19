package plan

proposal: fragments: "findings": {
	"issue":  44
	"title":  "Separate signal gaps from confirmed product failures"
	"source": ".admin/contracts/testing/modules/findings.cue"
	"owns": [
		".admin/contracts/testing/modules/findings.cue"
	]
	"obligation": "Compare independent detector results with expected effects. Route coverage gaps to #4 and substantiated defects to #5."
	"reject":     "Reject mismatched cases and unsupported causal claims. Do not file issues during classification."
	"needs": [
		"scenarios",
		"observability",
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"routing-matrix"
		]
	}
}
