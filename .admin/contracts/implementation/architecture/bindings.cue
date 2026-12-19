package plan

proposal: fragments: "bindings": {
	"issue":  27
	"title":  "Prove binding scope and modifier semantics"
	"source": ".admin/contracts/architecture/bindings.cue"
	"owns": [
		".admin/contracts/architecture/bindings.cue"
	]
	"obligation": "Evaluate layer, scope and required, ignored and forbidden modifiers across the finite matrix."
	"reject":     "Reject overlapping chords and wrong-layer actions. Keep historical bindings as fixtures."
	"needs": [
		"intent",
		"pinnacle",
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"modifier-matrix"
		]
	}
}
