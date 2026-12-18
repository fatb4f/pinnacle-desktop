package plan

proposal: fragments: "plugin": {
	"issue":      60
	"title":      "Bind capability requests to the installed plugin"
	"source":     ".admin/contracts/codex/modules/plugin.cue"
	"obligation": "Specify capability discovery, invocation and version binding at the worker boundary. Reuse the plugin implementation owned by #53."
	"ci": {
		"profile": "offline"
		"checks": [
			"capability-binding"
		]
	}
	"owns": [
		".admin/contracts/codex/modules/plugin.cue"
	]
	"reject": "Check the installed artifact identity, allowed capability and worktree adapter compatibility. Keep discovery free of side effects."
	"needs": [
		"domains"
	]
}
