package plan

proposal: fragments: "evidence": {
	"issue":      72
	"title":      "Separate behavioral failures from telemetry gaps"
	"source":     ".admin/contracts/conformance/modules/evidence.cue"
	"obligation": "Bind both observations to an independently supplied invocation. Evaluate behavior, instrumentation, transport and detector results separately. Keep promotion on hold."
	"ci": {
		"profile": "offline"
		"checks": [
			"bound-verdict"
		]
	}
	"owns": [
		".admin/contracts/conformance/modules/evidence.cue",
		".admin/contracts/conformance/check.py",
		".admin/contracts/conformance/native.py",
		".admin/contracts/conformance/test_native.py",
	]
	"needs": [
		"operations",
		"adversarial",
	]
	"reject": "Exercise paired controls, wrong reasons, prohibited effects, interrupted collection, stale or mixed bindings, swapped bytes and channel failures with independent expectations. Retain confirmed failures when a secondary channel is unknown."
}
