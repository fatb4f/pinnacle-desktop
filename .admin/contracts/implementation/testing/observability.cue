package plan

proposal: fragments: "observability": {
	"issue":  43
	"title":  "Compare presentation stalls with healthy runs"
	"source": ".admin/contracts/testing/modules/observability.cue"
	"owns": [
		".admin/contracts/testing/modules/observability.cue"
	]
	"obligation": "Correlate bounded marker, buffer, frame and window observations in paired controlled runs without recording terminal content."
	"reject":     "Identical event sequences during a confirmed stall imply a blind spot. Missing frame evidence stays inconclusive."
	"needs": [
		"scenarios"
	]
	"ci": {
		"profile": "nested"
		"checks": [
			"presentation-control"
		]
	}
}
