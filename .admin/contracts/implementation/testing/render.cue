package plan

proposal: fragments: "render": {
	"issue":  50
	"title":  "Render the test proposal from the portable plan"
	"source": ".admin/contracts/testing/modules/render.cue"
	"owns": [
		".admin/contracts/testing/modules/render.cue"
	]
	"obligation": "Regenerate the readable test plan and proposed evidence requirements using only exported JSON."
	"reject":     "Round-trip the plan without local state and detect missing invariant, routing or safety text."
	"needs": [
		"model"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"testing-roundtrip"
		]
	}
}
