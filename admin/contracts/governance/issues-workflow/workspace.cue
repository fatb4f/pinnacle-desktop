package issues

// The branch is the public worktree reference. Paths, clients and conversation
// references can only appear in the private join below.
#WorkspaceIssueReference: {
	key!:    #IssueKey & =~"^engineering:"
	number!: int & >=1
}

#WorkspaceGitRevision: string & =~"^([a-f0-9]{40}|[a-f0-9]{64})$"

#WorkspaceTracking: {
	let H = self
	apiVersion:          "factory.workspace-tracking/v1"
	repository!:         "fatb4f/pinnacle-desktop"
	governanceRevision!: #WorkspaceGitRevision
	umbrella!:           #WorkspaceIssueReference
	issue!: #WorkspaceIssueReference & {
		key:    !=H.umbrella.key
		number: !=H.umbrella.number
	}
	worktree!: {
		branch!:           string & =~"^(feat|fix|docs|chore|contracts|test)/\(H.issue.number)-[a-z0-9]+(-[a-z0-9]+)*$"
		baselineRevision!: #WorkspaceGitRevision
	}
	// Supply this only after observing the PR. Local execution and review
	// may legitimately point to different revisions.
	pullRequest?: {
		number!:       int & >=1 & !=H.issue.number & !=H.umbrella.number
		headBranch!:   H.worktree.branch
		headRevision!: #WorkspaceGitRevision
	}
}

#PrivateWorkspaceTracking: {
	let P = self
	handoff!: #WorkspaceTracking
	binding!: {
		issueKey!:          P.handoff.issue.key
		conversationRef!:   #NonEmptyString
		hostRef!:           #NonEmptyString
		worktreePath!:      #NonEmptyString
		branch!:            P.handoff.worktree.branch
		executionRevision!: #WorkspaceGitRevision
	}
}
