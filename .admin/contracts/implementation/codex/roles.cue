package plan

proposal: fragments: "roles": {
	"issue":      61
	"title":      "Separate the four lifecycle roles from execution domains"
	"source":     ".admin/contracts/codex/modules/roles.cue"
	"obligation": "Bind implementation, independent verification, review and integration assessment to distinct actors, with one verifier for all execution checks."
	"ci": {
		"profile": "offline"
		"checks": [
			"role-independence"
		]
	}
	"owns": [
		".admin/contracts/codex/modules/roles.cue"
	]
	"reject": "Check assignment, stage order and independence across handoffs. Keep the integration assessment advisory."
	"needs": [
		"domains"
	]
}
