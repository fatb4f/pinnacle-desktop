package proposal

// Proposed row for integration's #Plan. Only the owning fragment is declared
// here. Integration approves the ordered proposal, shared inputs and target.
let root = ".admin/contracts/worktrees"
worktrees: {
	name:       "worktrees"
	behavior:   ["worktrees.creation", "worktrees.isolation", "worktrees.retirement"]
	interfaces: ["worktrees.Receipt", "worktrees.SquashRecord", "worktrees.policy"]
	owns: ["\(root)/main.cue", "\(root)/instructions.cue", "\(root)/README.md",
		"\(root)/project.py", ".admin/worktrees.py"]
	tests:     ["\(root)/test_worktrees.py", "\(root)/test_guards.py"]
	artifacts: ["AGENTS.md", ".agents/AGENTS.md", "\(root)/DESKTOP.md"]
	checks:    ["worktree-lifecycle", "worktree-projections", "worktree-guards"]
	needs:     []
}
