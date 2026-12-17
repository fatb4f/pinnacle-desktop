package plan

proposal: fragments: "layout": {
	"issue":  51
	"title":  "Enforce the tracked tree and local exceptions"
	"source": ".admin/contracts/tree/layout.cue"
	"owns": [
		".admin/contracts/tree/layout.cue",
		".admin/contracts/tree/check.py",
		".admin/contracts/tree/test_tree.py",
		".github/workflows/tree.yml",
	]
	"obligation": "Validate the checkout and Git index independently against the repository layout, required generated files, lockfiles and permitted local paths."
	"reject":     "Reject new root clutter, missing required files, unsafe links and tracked paths hidden by ignore rules."
	"needs":      []
	"ci": {
		"profile": "offline"
		"checks": [
			"index-and-checkout"
		]
	}
}
