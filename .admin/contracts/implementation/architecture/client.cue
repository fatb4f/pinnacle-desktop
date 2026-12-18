package plan

proposal: fragments: "client": {
	"issue":  30
	"title":  "Bound client correlation and verify startup"
	"source": ".admin/contracts/architecture/client.cue"
	"owns": [
		".admin/contracts/architecture/client.cue"
	]
	"obligation": "Load a compatible manifest and executable pair. Correlate receipts and completions across the Rust and Python boundary with finite retention."
	"reject":     "Deliver completion before receipt processing resumes, then finish 10,000 requests. Verify bounded state, replay rejection and safe late delivery."
	"needs": [
		"control",
		"projections",
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"async-ordering"
		]
	}
}
