package plan

proposal: fragments: "evidence": {
	"issue":      65
	"title":      "Bind worker observations to promotion decisions"
	"source":     ".admin/contracts/codex/modules/evidence.cue"
	"obligation": "Require fresh, attributed observations for the four lifecycle stages and separate plugin, subagent and SDK execution. Reuse the template and CI evidence owners."
	"ci": {
		"profile": "offline"
		"checks": [
			"worker-evidence"
		]
	}
	"owns": [
		".admin/contracts/codex/modules/evidence.cue",
		".admin/contracts/codex/check.py",
	]
	"reject": "Reject incomplete, conflicting or stale evidence. Keep offline success separate from trusted approval and live authorization."
	"needs": [
		"sdk",
		"claims",
	]
}
