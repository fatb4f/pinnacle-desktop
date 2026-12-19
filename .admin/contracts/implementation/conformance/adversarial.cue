package plan

proposal: fragments: "adversarial": {
	"issue":      71
	"title":      "Generate a typed overflow beside its positive control"
	"source":     ".admin/contracts/conformance/modules/adversarial.cue"
	"obligation": "Increment only window_id at the uint32 limit. Provide raw encoded inputs to the future Rust harness before any conversion to a bounded integer."
	"ci": {
		"profile": "offline"
		"checks": [
			"paired-mutation"
		]
	}
	"owns": [
		".admin/contracts/conformance/modules/adversarial.cue"
	]
	"needs": [
		"compatibility"
	]
	"reject": "Reject missing or below-limit controls. Check that only the challenged value changes and a decoder that rejects everything cannot pass."
}
