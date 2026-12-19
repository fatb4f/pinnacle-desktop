package plan

proposal: fragments: "render": {
	"issue":  33
	"title":  "Rebuild the architecture proposal from portable data"
	"source": ".admin/contracts/architecture/render.cue"
	"owns": [
		".admin/contracts/architecture/render.cue"
	]
	"obligation": "Render the revision, boundaries and open verification requirements from the exported proposal alone."
	"reject":     "Reconstruct without repository or conversation access and compare to the reviewed rendering. Reject dropped requirements."
	"needs": [
		"verification"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"portable-render"
		]
	}
}
