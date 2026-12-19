package plan

proposal: fragments: "pinnacle": {
	"issue":  26
	"title":  "Check the compositor API and protocol boundary"
	"source": ".admin/contracts/architecture/pinnacle.cue"
	"owns": [
		".admin/contracts/architecture/pinnacle.cue"
	]
	"obligation": "Track the audited API domains and compare the compositor, adapter and controller against the same protobuf descriptor inputs."
	"reject":     "Reject the wrong descriptor or source pin before starting a nested session."
	"needs": [
		"baseline"
	]
	"ci": {
		"profile": "compositor"
		"checks": [
			"api-domain-coverage"
		]
	}
}
