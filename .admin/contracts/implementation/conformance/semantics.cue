package plan

proposal: fragments: "semantics": {
	"issue":      69
	"title":      "Specify the unsigned window identifier invariant"
	"source":     ".admin/contracts/conformance/modules/semantics.cue"
	"obligation": "Derive a reference decision over mathematical integers independently of the generator and native decoder."
	"ci": {
		"profile": "offline"
		"checks": [
			"integer-domain"
		]
	}
	"owns": [
		".admin/contracts/conformance/modules/semantics.cue"
	]
	"needs": [
		"compatibility"
	]
	"reject": "Check negative, zero, interior, maximum and first overflowing values. A generic decode error cannot establish an integer range rejection."
}
