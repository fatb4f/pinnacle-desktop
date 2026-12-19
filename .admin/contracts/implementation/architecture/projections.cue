package plan

proposal: fragments: "projections": {
	"issue":  28
	"title":  "Round-trip typed action and completion messages"
	"source": ".admin/contracts/architecture/projections.cue"
	"owns": [
		".admin/contracts/architecture/projections.cue"
	]
	"obligation": "Project the shared focus actions, ticket identity, direction and outcomes into typed Rust, Python and D-Bus representations."
	"reject":     "Reject unknown action IDs, mismatched completion actions, narrowing conversions and untrusted caller authority."
	"needs": [
		"intent"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"wire-roundtrip"
		]
	}
}
