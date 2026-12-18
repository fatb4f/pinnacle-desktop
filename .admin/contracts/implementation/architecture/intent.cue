package plan

proposal: fragments: "intent": {
	"issue":  24
	"title":  "Preserve the single desktop profile"
	"source": ".admin/contracts/architecture/intent.cue"
	"owns": [
		".admin/contracts/architecture/intent.cue"
	]
	"obligation": "Reconstruct the chosen action vocabulary, decision rationale and explicit tradeoffs for one Arch Wayland profile."
	"reject":     "Reject missing rationale and a second incompatible profile."
	"needs":      []
	"ci": {
		"profile": "offline"
		"checks": [
			"intent-reconstruction"
		]
	}
}
