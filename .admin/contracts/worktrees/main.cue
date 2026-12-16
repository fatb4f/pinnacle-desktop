package worktrees

// Single full checkout. Both disposable roles use named local branches.
policy: {
	roles:      ["integration", "test"]
	base:       "refs/remotes/origin/main"
	primary:    "refs/heads/main"
	topic:      "(feat|fix|docs|chore|contracts|test)/[1-9][0-9]*-[a-z0-9]+(-[a-z0-9]+)*"
	testPrefix: "pinnacle-test/"
	marker:     "pinnacle-worktree-v1"
	retirement: {
		trigger: "primary-post-merge"
		order:   [policy.roles[1], policy.roles[0]]
		require: ["primary-at-base", "owned", "idle", "clean-including-ignored",
			"topic-advanced", "baseline-ancestor", "test-pin-unchanged", "all-heads-integrated"]
		force:          false
		deleteBranches: false
	}
}

// Embedded in the standalone adapter so a hook can run a reviewed local copy.
python: """
	MAIN = "\(policy.base)"
	PRIMARY = "\(policy.primary)"
	TOPIC = re.compile(r"\(policy.topic)")
	TEST_PREFIX = "\(policy.testPrefix)"
	MARK = "\(policy.marker)"
	ORDER = ("\(policy.retirement.order[0])", "\(policy.retirement.order[1])")


	class Receipt(TypedDict):
	    role: Literal["\(policy.roles[0])", "\(policy.roles[1])"]
	    topic: str
	    start: str
	"""

#Receipt: {
	role!:  policy.roles[0] | policy.roles[1]
	topic!: string & =~"^\(policy.topic)$"
	start!: string & =~"^([0-9a-f]{40}|[0-9a-f]{64})$"
}
