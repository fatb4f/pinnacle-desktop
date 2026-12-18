package plan

proposal: fragments: "domains": {
	"issue":      59
	"title":      "Bind clients to the five execution domains"
	"source":     ".admin/contracts/codex/modules/domains.cue"
	"obligation": "Keep the calling client, controller, selected worker and active profile separate. Treat Android as a controller for the two remote domains."
	"ci": {
		"profile": "offline"
		"checks": [
			"worker-interface"
		]
	}
	"owns": [
		".admin/contracts/codex/modules/domains.cue",
		".admin/contracts/codex/modules/architecture.cue",
		".admin/contracts/codex/README.md",
	]
	"reject": "Reject an unknown domain, a stale active profile or a local Android target. Record local and remote observations separately."
	"needs":  []
}
