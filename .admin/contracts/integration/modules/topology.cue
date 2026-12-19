@experiment(functions)

package modules

import "list"

proposal: {
	entrypoint: "main.cue"
	fragment:   "One CUE file declares each implementation boundary and owns its code, projections and tests."
	workflow:   ["declare interfaces", "create one integration worktree", "branch each fragment from integration", "review each fragment PR into integration", "test the integrated commit in isolation", "squash the final PR into main"]
	lifecycle:  ["declared", "contracted", "implementing", "verifying", "reviewing", "integrated", "promoted"]
	feedback: {
		failure: "Return to implementation on a failed check or blocking finding."
		drift:   "Mark affected fragments and all dependents stale. Reverify before promotion."
		cleanup: "Lock active trees. Retire clean trees only after promotion. Never force removal."
	}
	evidence: "Retain the proposal, reviewed PR numbers, commit pins, input digests and normalized OTel receipts with the final PR."
}
_name: string & =~"^[a-z][a-z0-9_-]*$"
_path: string & =~"^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*$" & !~"(^|/)[.]{1,2}(/|$)"
#Proposal: {
	layout!: "flat" | "modules"
	topic!:  _name
	root!:   _path
	target!: "offline" | "runtime"
	fragments!: [...{
		name!: _name & !="main"
		owns!: [..._path]
		// Include all prerequisites in topological order, including indirect ones.
		needs!: [..._name] & list.UniqueItems()
	}] & list.MinItems(1)
}
_routes: {
	entrypoint:  _path
	integration: {worktree: string, head: string, base: "main", merge: "squash"}
	test:        {branchName: string, commitAllowed: false}
	fragments:   [...{name: _name, head: string, worktree: string, base: string, paths: [..._path], needs: [..._name], dependenciesValid: true}]
	exclusive:   true
}
#PlanFn: func(p: #Proposal) -> _routes
_plan: func(p: #Proposal) -> _routes: {
	let directory = {flat: p.root, modules: "\(p.root)/modules"}[p.layout]
	let branch = "integration/\(p.topic)"
	entrypoint:  "\(p.root)/main.cue"
	integration: {worktree: branch, head: branch, base: "main", merge: "squash"}
	test:        {branchName: "pinnacle-test/\(branch)", commitAllowed: false}
	fragments: [for i, f in p.fragments {
		let ref = "fragment/\(p.topic)/\(f.name)"
		name:              f.name
		head:              ref
		worktree:          ref
		base:              branch
		paths:             ["\(directory)/\(f.name).cue", for path in f.owns {path}]
		needs:             f.needs
		dependenciesValid: true & (len([for dep in f.needs if !list.Contains([for j, g in p.fragments if j < i {g.name}], dep) {dep}]) == 0 && len([for g in p.fragments if list.Contains(f.needs, g.name) for d in g.needs if !list.Contains(f.needs, d) {d}]) == 0)
	}]
	exclusive: true & list.UniqueItems([entrypoint, for f in fragments for path in f.paths {path}])
}
#Plan: #PlanFn & _plan
