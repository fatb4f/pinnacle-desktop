@experiment(functions)

package schema

import "list"

#Key:      string & =~"^[a-z][a-z0-9-]{0,62}$"
#Issue:    int & >0
#CheckSet: [#Key, ...#Key] & list.UniqueItems()
#Subject: {
	issue!:      #Issue
	title!:      string & !=""
	obligation!: string & !=""
	source!:     string & =~"^\\.admin/contracts/[a-z]+/(modules/|assets/)?[a-z-]+\\.cue$"
	ci!: {
		profile!: "offline" | "compositor" | "nested"
		checks!:  #CheckSet
	}
}

#Fragment: {
	#Subject...
	reject!: string & !=""
	needs!:  [...#Key] & list.UniqueItems()
	owns!:   [string & !="", ...string] & list.UniqueItems()
}

#Proposal: {
	topic!:     #Key
	umbrella!:  #Issue
	milestone!: {number!: #Issue, title!: #Key}
	baseline!:  string & =~"^[a-f0-9]{40}$"
	status!:    "merged-source" | "proposed-source"
	main!:      #Subject
	order!:     [#Key & !="main", ...#Key & !="main"] & list.UniqueItems()
	fragments!: {[#Key & !="main"]: #Fragment}
	_size:      len(order) & len(fragments)
	_issues:    [umbrella, main.issue, for name in order {fragments[name].issue}] & list.UniqueItems()
	_paths:     [for name in order for path in fragments[name].owns {path}] & list.UniqueItems()
	// Each edge must point to an earlier declaration. Unknown or cyclic edges fail.
	_edges: [for i, name in order for dep in fragments[name].needs {list.Contains(order[:i], dep) & true}]
}

#Requests: func(p: #Proposal) -> _: {
	main: {
		topic:   p.topic
		unit:    "main"
		profile: p.main.ci.profile
		checks:  p.main.ci.checks
	}
	for name in p.order {
		(name): {
			topic:   p.topic
			unit:    name
			profile: p.fragments[name].ci.profile
			checks:  p.fragments[name].ci.checks
		}
	}
}
