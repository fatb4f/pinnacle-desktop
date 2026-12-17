package plan

proposal: fragments: "lifecycle": {
	"issue":  52
	"title":  "Protect named worktrees and verify retirement"
	"source": ".admin/contracts/worktrees/main.cue"
	"owns": [
		".admin/contracts/worktrees/main.cue",
		".admin/worktrees.py",
		".admin/contracts/worktrees/test_worktrees.py",
	]
	"obligation": "Preserve existing named checkout and isolated test guarantees. Qualify pinned fragment creation and independent ancestry or squash proof against #8 and #9."
	"reject":     "Hold for dirty, ignored, locked or active checkouts, stale pins, private refs, unpublished history or missing proof. Never force removal or delete branches."
	"needs":      []
	"ci": {
		"profile": "offline"
		"checks": [
			"retirement-guards"
		]
	}
}
