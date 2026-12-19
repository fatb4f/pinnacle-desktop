package plan

proposal: fragments: "architecture": {
	"issue":  40
	"title":  "Register testing functions and ownership"
	"source": ".admin/contracts/testing/modules/architecture.cue"
	"owns": [
		".admin/contracts/testing/modules/architecture.cue"
	]
	"obligation": "Use the template registry to declare the testing surface and qualification policy for the classifier."
	"reject":     "Detect an omitted export, an incorrect signature or an unregistered function before running scenarios."
	"needs":      []
	"ci": {
		"profile": "offline"
		"checks": [
			"testing-registry"
		]
	}
}
