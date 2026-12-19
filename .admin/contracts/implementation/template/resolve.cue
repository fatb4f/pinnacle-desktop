package plan

proposal: fragments: "resolve": {
	"issue":  37
	"title":  "Resolve a public declaration by name"
	"source": ".admin/contracts/template/modules/resolve.cue"
	"owns": [
		".admin/contracts/template/modules/resolve.cue"
	]
	"obligation": "Look up a symbol in the compiled catalog and preserve its owner, kind and signature."
	"reject":     "Reject unknown names and ambiguous ownership without a fallback."
	"needs": [
		"build"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"symbol-resolution"
		]
	}
}
