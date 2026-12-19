package plan

proposal: fragments: "replay": {
	"issue":  45
	"title":  "Derive deduplicated replay candidates"
	"source": ".admin/contracts/testing/modules/replay.cue"
	"owns": [
		".admin/contracts/testing/modules/replay.cue"
	]
	"obligation": "Minimize a sanitized recipe and require repeated clean-state reproduction before emitting a candidate."
	"reject":     "Suppress inconsistent reproductions, sensitive inputs and duplicate fingerprints. Never publish automatically."
	"needs": [
		"findings"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"clean-replay"
		]
	}
}
