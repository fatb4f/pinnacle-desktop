package plan

proposal: fragments: "handoff": {
	"issue":      63
	"title":      "Verify cross-client handoffs and source recovery"
	"source":     ".admin/contracts/codex/modules/handoff.cue"
	"obligation": "Bind a transfer to the original Git object, prerequisites, reviewed base, worker revision, run and previous result."
	"ci": {
		"profile": "offline"
		"checks": [
			"source-recovery"
		]
	}
	"owns": [
		".admin/contracts/codex/modules/handoff.cue"
	]
	"reject": "Require matching commit and tree identities and a validated reply before the next stage. Keep private transfers out of Git."
	"needs": [
		"roles"
	]
}
