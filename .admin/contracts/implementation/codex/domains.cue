package plan

proposal: fragments: "domains": {
	"issue":      59
	"title":      "Bind clients to the five execution domains"
	"source":     ".admin/contracts/codex/modules/domains.cue"
	"obligation": "Keep the calling client, controller, selected worker and active profile separate. Treat Android as a controller for the two remote domains. Project each CUE domain into a uv workspace profile under codex/workers with a remote configuration, Desktop Git and worktree previews plus local environment actions, or terminal instructions. Inherit the selected remote profile on Android."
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
	"reject": "Reject an unknown domain, a stale active profile, configuration drift, a local Android target or a controller override. Record local and remote observations separately."
	"needs":  []
}
