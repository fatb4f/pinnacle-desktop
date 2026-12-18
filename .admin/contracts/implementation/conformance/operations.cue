package plan

proposal: fragments: "operations": {
	"issue":      70
	"title":      "Constrain decoder effects independently of acceptance"
	"source":     ".admin/contracts/conformance/modules/operations.cue"
	"obligation": "Derive the expected reason and permitted effects for each isolated decoder case. Reserve emission after a valid input for a separate integrated test."
	"ci": {
		"profile": "offline"
		"checks": [
			"decoder-effects"
		]
	}
	"owns": [
		".admin/contracts/conformance/modules/operations.cue"
	]
	"needs": [
		"semantics"
	]
	"reject": "Require a measured zero on both paths. A confirmed dispatch violates the contract even if decoding or detector evidence is missing."
}
