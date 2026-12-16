@experiment(functions)
package issues

import "list"

#Key: #IssueKey
#Handoff: {
	issue:        int & >0
	key:          #Key
	parent:       int & >0
	parentKey:    #Key
	milestone:    string & =~"^[a-z0-9][a-z0-9-]{0,63}$"
	disposition:  "keep-open" | "close-on-merge"
	issueComment: int & >0
	prComment:    int & >0
	evidence!: [=~"^[a-f0-9]{64}$"]: string & =~"^https://github.com/"
}

// Verified endpoints and outcome vocabulary for the reporting adapter.
#Surface: or([for _, surfaces in modules for name, _ in surfaces {name}])
policy: {
	mode:      "reporting"
	promotion: {sameHeadEvidenceInvalidation: "required", explicitApproval: "required"}
	routing: {
		issue:   ["github-mcp", "github-rest", "gh-api-rest"]
		pr:      ["gh-pr-view", "github-mcp", "github-rest", "gh-api-rest"]
		rest:    ["github-rest", "gh-api-rest"]
		graphql: ["github-graphql", "gh-api-graphql"]
	}
	api: {
		hierarchy:   ["PullRequest.body canonical work and parent URLs", "issues/{issue}", "issues/{issue}/parent"]
		association: ["PullRequest.closingIssuesReferences", "Issue.closedByPullRequestsReferences"]
		reciprocity: ["issues/comments/{issueComment}", "issues/comments/{prComment}"]
		acceptance:  ["Comment.author/editor/lastEditedAt/body", "WorkflowRun.pull_requests.base", "issues/{issue}.body", "pulls/{pr}/reviews/{id}", "issues/comments/{id}", "actions/runs/{id}"]
		disposition: ["PullRequest.commits", "PullRequest.mergeStateStatus", "PullRequest.closingIssuesReferences", "Repository.defaultBranchRef", "CrossReferencedEvent.willCloseTarget", "Commit.statusCheckRollup", "pulls/{pr}", "issues/{issue}"]
	}
	// This personal repository delegates judgment to its owner.
	decisionLogins: ["fatb4f"]
	statusContext:  "Host / GitHub governance"
	statusStates:   {pass: "success", fail: "failure", unverified: "error"}
}

// A complete negative and a positive observation conflict. Missing directions
// contribute no vote. An empty or wholly negative set preserves keep-open intent.
#Association: {
	observations: [string]: bool
	let values = [for _, matched in observations {matched}]
	if !list.Contains(values, true) {state: "unverified"}
	if list.Contains(values, true) && list.Contains(values, false) {state: "fail"}
	if list.Contains(values, true) && !list.Contains(values, false) {state: "pass"}
}

#State: "pass" | "fail" | "unverified"
#Finding: {
	state:      #State
	detail:     string & !=""
	source?:    string
	criterion?: string & =~"^[a-f0-9]{64}$"
	surfaces?:  [...#Surface]
}
#Outcome: {
	findings: [#Finding, ...#Finding]
	state:    #Rollup([for f in findings {f.state}])
}
#Report: {
	head: string & =~"^[0-9a-f]{40}$"
	pr:   int & >0
	acquisition: [...{
		scope:     string
		operation: string
		surface:   #Surface
		result:    "observed" | "unavailable" | "conflict"
		detail?:   string
	}]
	checks: {for k, _ in policy.api {(k): #Outcome}}
	state:  #Rollup([for _, c in checks {c.state}])
}

#Rollup: func(states: [#State, ...#State]) -> #State: {
	if list.Contains(states, "fail") {"fail"}
	if !list.Contains(states, "fail") && list.Contains(states, "unverified") {"unverified"}
	if !list.Contains(states, "fail") && !list.Contains(states, "unverified") {"pass"}
}

modules: gh: {"gh-pr-view": ["pr"], "gh-api-rest": ["issue", "pr", "rest"], "gh-api-graphql": ["graphql"]}

modules: graphql: {"github-graphql": ["graphql"]}

modules: rest: {"github-rest": ["issue", "pr", "rest"]}

modules: mcp: {"github-mcp": ["issue", "pr"]}

modules: git: {"git-ls-remote": ["head"]}

policy: codexReview: {receipt: "#CodexReview", mode: "advisory"}

// A review of the full PR diff, conducted in a clean, detached worktree.
// The immutable local base ref is populated from the PR's observed base SHA.
#ReviewSHA: string & =~"^[0-9a-f]{40}$"
#ReviewRevision: {
	head:    #ReviewSHA
	base:    #ReviewSHA
	baseRef: string & !=""
}

#CodexReview: {
	repository: string & =~"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"
	pr:         int & >0
	target:     #ReviewRevision
	argv:       ["codex", "review", "--base", "refs/factory/review-base/\(target.base)"]
	cliVersion: string & !=""
	// Compare GitHub's post-run snapshot and the revisions used locally.
	observedAfter: #ReviewRevision | null
	checkout:      {head: #ReviewSHA, base: #ReviewSHA, clean: bool, detached: bool}
	exitCode:      int | null
	// Retain the final review output at an authorized location, separately from diagnostics.
	output: null | {
		source: string & !=""
		sha256: string & =~"^[0-9a-f]{64}$"
	}
	// Parsed/recorded from the actual final review text, independently of exitCode.
	conclusion: "findings" | "no-findings" | "unavailable"
	findings: [...{
		summary:   string & !=""
		path?:     string & !=""
		line?:     int & >0
		priority?: "P0" | "P1" | "P2" | "P3"
	}]
	if conclusion == "findings" {findings: [_, ...]}
	if conclusion == "no-findings" {findings: []}

	let usable = exitCode == 0 && output != null && conclusion != "unavailable" &&
		checkout.clean && checkout.detached && checkout.head == target.head &&
		checkout.base == target.base && observedAfter == target
	if usable {result: conclusion}
	if !usable {result: "unverified"}
}

// A PR may refer to a registered umbrella only as a parent. This is a
// consistency check against an observed child, never a grant to merge or close.
#BindHandoff: func(h: #Handoff, child: #ObservedIssue, parentIssue: #Identity) -> #Handoff: {
	let approvedParent = parentIssue & {state: "open", key: or([for _, r in #Routes {r.key}])}
	h & {
		issue: child.number & !=approvedParent.number
		key:   child.key
		for _, r in #Routes {key: !=r.key}
		parent:    approvedParent.number
		parentKey: approvedParent.key & child.parentKey
	}
}
