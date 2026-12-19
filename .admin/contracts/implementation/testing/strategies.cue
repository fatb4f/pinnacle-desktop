package plan

proposal: fragments: "strategies": {
	"issue":  42
	"title":  "Exercise stateful controller guard ordering"
	"source": ".admin/contracts/testing/modules/strategies.cue"
	"owns": [
		".admin/contracts/testing/modules/strategies.cue"
	]
	"obligation": "Derive reproducible requests, admission decisions, transitions and execution rechecks using the controller vocabulary."
	"reject":     "Vary target identity, lock, epoch and interrupted readback. Require no target substitution and no duplicate mutation."
	"needs": [
		"scenarios"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"stateful-recheck"
		]
	}
}
