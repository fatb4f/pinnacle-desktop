package worktrees

// Single full checkout. All roles use named local branches.
policy: {
	roles:             ["integration", "test", "fragment"]
	base:              "refs/remotes/origin/main"
	primary:           "refs/heads/main"
	name:              "[a-z][a-z0-9_-]*"
	integrationPrefix: "integration/"
	fragmentPrefix:    "fragment/"
	topic:             "(\(policy.integrationPrefix)\(policy.name)|(feat|fix|docs|chore|contracts|test)/[1-9][0-9]*-[a-z0-9]+(-[a-z0-9]+)*)"
	testPrefix:        "pinnacle-test/"
	marker:            "pinnacle-worktree-v1"
	retirement: {
		trigger:  "primary-post-merge"
		squash:   {automatic: false, require: ["explicit-integration-pin", "unchanged-test-pin", "squash-on-main", "same-tree", "base-in-parent", "fragments-in-integration"]}
		fragment: {start: "integration-head", target: "integration", merge: "preserve-ancestry"}
		order:    [policy.roles[1], policy.roles[2], policy.roles[0]]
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
	INTEGRATION_PREFIX = "\(policy.integrationPrefix)"
	FRAGMENT_PREFIX = "\(policy.fragmentPrefix)"
	NAME = re.compile(r"\(policy.name)")
	TEST_PREFIX = "\(policy.testPrefix)"
	MARK = "\(policy.marker)"
	ORDER = ("\(policy.retirement.order[0])", "\(policy.retirement.order[1])", "\(policy.retirement.order[2])")


	class Receipt(TypedDict):
	    role: Literal["\(policy.roles[0])", "\(policy.roles[1])", "\(policy.roles[2])"]
	    topic: str
	    fragment: NotRequired[str]
	    start: str
	"""

#Receipt: {
	role!: policy.roles[0] | policy.roles[1] | policy.roles[2]
	if role == "fragment" {fragment!: string & =~"^\(policy.name)$" & !="main", topic: =~"^integration/"}
	topic!: string & =~"^\(policy.topic)$"
	start!: string & =~"^([0-9a-f]{40}|[0-9a-f]{64})$"
}
