package plan

proposal: fragments: "extensions": {
	"issue":  31
	"title":  "Isolate optional policy evaluation"
	"source": ".admin/contracts/architecture/extensions.cue"
	"owns": [
		".admin/contracts/architecture/extensions.cue"
	]
	"obligation": "Allow optional Steel evaluation over finite projected data. Recheck returned choices against controller authority."
	"reject":     "Reject forged handles, cycles, out-of-domain targets and resource overruns. Preserve the last good policy on reload failure."
	"needs": [
		"control",
		"projections",
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"extension-isolation"
		]
	}
}
