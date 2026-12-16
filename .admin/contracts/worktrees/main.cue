package worktrees

import "strings"

let issue = "[1-9][0-9]*"
let legacy = "(feat|fix|docs|chore|contracts|test)/\(issue)-[a-z0-9]+(-[a-z0-9]+)*"

// Preserve published #Plan identifiers and existing issue-based routes.
policy: {
	roles:          ["integration", "test", "fragment"]
	base:           "refs/remotes/origin/main"
	primary:        "refs/heads/main"
	name:           "[a-z][a-z0-9_-]*"
	topic:          "(integration/(\(issue)-)?\(policy.name)|\(legacy))"
	fragmentPrefix: "fragment/"
	testPrefix:     "pinnacle-test/"
	marker:         "pinnacle-worktree-v1"
	creation: {
		pin:         "approved-full-commit"
		integration: "cached-origin-main"
		fragment:    {start: "integration-head", target: "integration", merge: "preserve-ancestry"}
		test:        {start: "integration-head", commitAllowed: false}
	}
	retirement: {
		trigger: "primary-post-merge"
		order:   [policy.roles[1], policy.roles[2], policy.roles[0]]
		require: ["primary-at-base", "owned", "idle", "clean-including-ignored",
			"topic-advanced", "baseline-ancestor", "test-pin-unchanged", "all-heads-integrated",
			"complete-head-history", "revalidate-group-before-each-removal"]
		proof: ["ancestry", "reviewed-squash-with-independent-merge-tree"]
		squash: {automatic: false, require: ["trusted-retirement-digest", "explicit-head-and-squash",
			"tested-head", "single-parent-on-main", "nonempty-tested-tree", "independent-merge-tree"]}
		force:          false
		deleteBranches: false
	}
}

// Embedded in the standalone adapter so a hook can run a reviewed local copy.
python: """
	MAIN = "\(policy.base)"
	PRIMARY = "\(policy.primary)"
	TOPIC = re.compile(
	    r"\(policy.topic)"
	)
	FRAGMENT_PREFIX = "\(policy.fragmentPrefix)"
	NAME = re.compile(r"\(policy.name)")
	TEST_PREFIX = "\(policy.testPrefix)"
	MARK = "\(policy.marker)"
	ORDER = ("\(policy.retirement.order[0])", "\(policy.retirement.order[1])", "\(policy.retirement.order[2])")


	class Receipt(TypedDict):
	    role: Literal["\(policy.roles[0])", "\(policy.roles[1])", "\(policy.roles[2])"]
	    topic: str
	    fragment: NotRequired[str]
	    branch: NotRequired[str]
	    start: str
	"""

_oid: string & =~"^([0-9a-f]{40}|[0-9a-f]{64})$" & !~"^0+$"
#Receipt: {
	role!:  or(policy.roles)
	topic!: string & =~"^\(policy.topic)$"
	start!: _oid
	if role == "fragment" {
		let task = strings.Split(topic, "/")[1]
		let prefix = {
			if task =~ "^[0-9]" {strings.Split(task, "-")[0] + "-"}
			if task !~ "^[0-9]" {task + "/"}
		}

		// The two private marker layouts are mutually exclusive.
		{fragment!: string & =~"^\(policy.name)$" & !="main" & !="integration" & !="unowned", branch?: _|_} |
			{branch!: string & =~"^fragment/\(prefix)\(policy.name)$" & !~"^fragment/\(prefix)(main|integration|unowned)$", fragment?: _|_}
	}
}

// Authenticated externally. Local Git must still prove the landing independently.
#SquashRecord: {
	topic!:    string & =~"^\(policy.topic)$"
	number!:   int & >0
	base!:     _oid
	head!:     _oid
	reviewed!: _oid & head
	squash!:   _oid
	tree!:     _oid
	merged!:   true
	approved!: true
	blockers!: 0
}
