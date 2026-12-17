package plan

proposal: fragments: "instructions": {
	"issue":  53
	"title":  "Keep the repository and Desktop guidance synchronized"
	"source": ".admin/contracts/worktrees/instructions.cue"
	"owns": [
		".admin/contracts/worktrees/instructions.cue",
		"AGENTS.md",
		".agents/AGENTS.md",
		".admin/contracts/worktrees/DESKTOP.md",
		".admin/contracts/worktrees/project.py",
	]
	"obligation": "Project the approved worktree rules into AGENTS.md and the Desktop preview from a single instructions contract."
	"reject":     "Fail on generated drift, unsupported checkout instructions or disclosure of machine-private data. Leave account preferences alone."
	"needs": [
		"lifecycle"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"instruction-drift"
		]
	}
}
