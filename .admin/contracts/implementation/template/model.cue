package plan

proposal: fragments: "model": {
	"issue":  34
	"title":  "Validate public module declarations"
	"source": ".admin/contracts/template/modules/model.cue"
	"owns": [
		".admin/contracts/template/modules/model.cue"
	]
	"obligation": "Constrain module names, exports and typed function signatures so each name has a single owner."
	"reject":     "Reject unknown owners, duplicate names and functions without a compatible signature."
	"needs":      []
	"ci": {
		"profile": "offline"
		"checks": [
			"schema-negatives"
		]
	}
}
