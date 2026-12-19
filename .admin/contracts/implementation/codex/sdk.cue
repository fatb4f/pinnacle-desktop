package plan

proposal: fragments: "sdk": {
	"issue":      62
	"title":      "Constrain isolated SDK execution"
	"source":     ".admin/contracts/codex/modules/sdk.cue"
	"obligation": "Bind fresh SDK sessions to the admitted task and reviewed source. Require isolation and separate execution observations for plugin, subagent and SDK."
	"ci": {
		"profile": "offline"
		"checks": [
			"sdk-isolation"
		]
	}
	"owns": [
		".admin/contracts/codex/modules/sdk.cue"
	]
	"reject": "Keep private credentials outside artifacts. Verify isolated execution separately from transport fixtures."
	"needs": [
		"plugin",
		"roles",
	]
}
