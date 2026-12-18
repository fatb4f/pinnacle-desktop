package plan

proposal: fragments: "control": {
	"issue":  29
	"title":  "Enforce admission, ticket and target invariants"
	"source": ".admin/contracts/architecture/control.cue"
	"owns": [
		".admin/contracts/architecture/control.cue"
	]
	"obligation": "Bind owner, epoch and original target at admission. Allocate unique bounded tickets and revalidate authority, lock and identity at execution."
	"reject":     "Substitute a different eligible window on the same output and observe zero mutations. Test replay, exhaustion and unknown lock state."
	"needs": [
		"projections",
		"pinnacle",
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"target-identity"
		]
	}
}
