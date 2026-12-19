package plan

proposal: fragments: "architecture": {
	"issue":  36
	"title":  "Keep registry and public projections aligned"
	"source": ".admin/contracts/template/modules/architecture.cue"
	"owns": [
		".admin/contracts/template/modules/architecture.cue"
	]
	"obligation": "Declare public functions and schemas together with their owning modules. Regenerate the entry point with the template projector."
	"reject":     "Fail when the registry, module symbols or committed main.cue differ at an intermediate revision."
	"needs": [
		"build"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"registry-drift"
		]
	}
}
