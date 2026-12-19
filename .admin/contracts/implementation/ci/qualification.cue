package plan

proposal: fragments: "qualification": {
	"issue":  22
	"title":  "Derive CI plans and evaluate fresh evidence"
	"source": ".admin/contracts/ci/main.cue"
	"owns": [
		".admin/contracts/ci/main.cue",
		".admin/contracts/ci/modules/architecture.cue",
		".admin/contracts/ci/modules/profile.cue",
		".admin/contracts/ci/modules/evidence.cue",
		".admin/contracts/ci/modules/promotion.cue",
		".admin/contracts/ci/profiles/main.cue",
		".admin/contracts/ci/profiles/conformance.cue",
		".admin/contracts/ci/check.py",
		".admin/contracts/ci/README.md",
		".github/workflows/contract-qualification.yml",
	]
	"obligation": "Project every proposal and fragment through the registered CI functions. Bind each required observation to its head, base, tree, artifact, checks, clock, run and attempt. Include worker and conformance requests. Keep synthetic results separate from fresh Host evidence."
	"reject":     "Reject a missing span, duplicate check, stale observation, rerun substitution or a cache hit offered as evidence. Keep merge and deployment disabled."
	"needs":      []
	"ci": {
		"profile": "offline"
		"checks": [
			"evidence-binding"
		]
	}
}
