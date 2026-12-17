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
		".admin/contracts/codex/openai-plugin/README.md",
		".admin/contracts/codex/openai-plugin/main.cue",
		".admin/contracts/codex/openai-plugin/marketplace/.agents/plugins/marketplace.json",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/README.md",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/agents/pinnacle-implementer.toml",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/agents/pinnacle-integrator.toml",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/agents/pinnacle-reviewer.toml",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/agents/pinnacle-verifier.toml",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/plugin.json",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/pyproject.toml",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/scripts/events.py",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/scripts/generated.py",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/scripts/host.py",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/scripts/lifecycle_policy.py",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/scripts/policy.json",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/scripts/sdk_worker.py",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/skills/actions/SKILL.md",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/skills/commit/SKILL.md",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/skills/github-review/SKILL.md",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/skills/publish/SKILL.md",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/skills/pull-request/SKILL.md",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/skills/retire/SKILL.md",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/skills/review/SKILL.md",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/skills/worktree/SKILL.md",
		".admin/contracts/codex/openai-plugin/marketplace/plugins/pinnacle-host/uv.lock",
		".admin/contracts/codex/openai-plugin/modules/architecture.cue",
		".admin/contracts/codex/openai-plugin/modules/routes.cue",
		".admin/contracts/codex/openai-plugin/modules/surfaces.cue",
		".admin/contracts/codex/openai-plugin/modules/workers.cue",
		".admin/contracts/codex/openai-plugin/project.py",
		".admin/contracts/codex/openai-plugin/qualify.py",
		".admin/contracts/codex/openai-plugin/test_adapters.py",
		".admin/contracts/codex/openai-plugin/test_cycle.py",
		".admin/contracts/codex/openai-plugin/test_events.py",
		".admin/contracts/codex/openai-plugin/test_plugin.py",
		".admin/contracts/codex/openai-plugin/test_sdk.py",
		".admin/contracts/codex/openai-plugin/verify_install.py",
	]
	"obligation": "Project the approved worktree rules into AGENTS.md and the Desktop preview from a single instructions contract. Pilot the same rules in the private plugin under #53."
	"reject":     "Fail on generated drift, unsupported checkout instructions or disclosure of machine-private data. Leave account preferences alone."
	"needs": [
		"lifecycle"
	]
	"ci": {
		"profile": "offline"
		"checks": [
			"instruction-drift", "plugin-lifecycle",
		]
	}
}
