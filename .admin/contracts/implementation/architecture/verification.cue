package plan

proposal: fragments: "verification": {
	"issue":  32
	"title":  "Compare language adapters and runtime readback"
	"source": ".admin/contracts/architecture/verification.cue"
	"owns": [
		".admin/contracts/architecture/verification.cue",
		".admin/contracts/architecture/verify.py",
	]
	"obligation": "Run independent reference fixtures against locked dependencies, generated adapters and a controlled nested compositor. Match window identity across create, focus and destroy."
	"reject":     "Fail on fresh dependency resolution, mismatched readback or missing Collector drain. Keep synthetic results distinct from hosted observations."
	"needs": [
		"client",
		"bindings",
		"extensions",
	]
	"ci": {
		"profile": "nested"
		"checks": [
			"locked-conformance"
		]
	}
}
