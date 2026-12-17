package plan

proposal: fragments: "evidence": {
	"issue":  38
	"title":  "Bind normalized observations to a run"
	"source": ".admin/contracts/template/modules/evidence.cue"
	"owns": [
		".admin/contracts/template/modules/evidence.cue"
	]
	"obligation": "Validate the artifact and contract measurements, expected checks, run identity, timestamps and independent observation."
	"reject":     "Reject foreign digests, malformed spans, wrong run IDs and inconsistent clocks."
	"needs": [
		"model"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"binding-integrity"
		]
	}
}
