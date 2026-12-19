package plan

proposal: fragments: "build": {
	"issue":  35
	"title":  "Build the deterministic export catalog"
	"source": ".admin/contracts/template/modules/build.cue"
	"owns": [
		".admin/contracts/template/modules/build.cue"
	]
	"obligation": "Derive sorted public symbols and their source module index from the declared specification."
	"reject":     "Reorder the inputs and compare outputs. Reject duplicates and unresolved signatures."
	"needs": [
		"model"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"deterministic-catalog"
		]
	}
}
