package plan

proposal: fragments: "baseline": {
	"issue":  25
	"title":  "Separate installed behavior from migration goals"
	"source": ".admin/contracts/architecture/baseline.cue"
	"owns": [
		".admin/contracts/architecture/baseline.cue"
	]
	"obligation": "Reproduce the recorded Lua launch, bindings and Python packaging baseline from the pinned repository snapshot."
	"reject":     "A proposed Rust client must never appear as an installed service in the baseline."
	"needs": [
		"intent"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"baseline-parity"
		]
	}
}
