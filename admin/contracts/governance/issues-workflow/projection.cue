@experiment(functions)
package issues

import (
	"list"
	"strings"
)

#Projection: {
	key:         #IssueKey
	title:       #Line
	managedBody: string
	labels:      [...#Line]
	state:       "open" | "closed"
	parentKey:   null | #IssueKey
	runs:        [...#Line]
	evidence:    [...#Line]
}

_lines: func(lines: [...string]) -> string: strings.Join(lines, "\n")
_section: func(lines: [...string]) -> string: {
	if len(lines) == 0 {"None"}
	if len(lines) > 0 {_lines(lines)}
}

_project: func(d: #Desired) -> #Projection: {
	let i = d.issue
	let gh = #GitHubIssueProjection & {issue: i, title: d.title}
	let routeInfo = #Routes[d.route]
	let terminal = i.state == "done" || i.state == "suppressed"
	key:   i.key
	title: d.title
	if terminal {state: "closed"}
	if !terminal {state: "open"}
	if d.role == "child" {
		parentKey: routeInfo.key
		labels:    gh.managedLabels
	}
	if d.role == "umbrella" {
		parentKey: null
		labels:    list.Concat([gh.managedLabels, [routeInfo.label]])
	}
	let deps = [if i.dependencies != _|_ for dep in i.dependencies {"- \(dep.relation) \(dep.key)"}]
	let refs = [if i.references != _|_ for r in i.references {"- \(r.kind) \(r.ref)"}]
	let end = [
		"## References", _section(refs), "", "---",
		"factory-schema: \(i.apiVersion)",
		"factory-issue-key: \(i.key)",
		"factory-origin: \(i.origin)",
		"factory-entity-kind: \(i.entity.kind)",
		"factory-entity-id: \(i.entity.id)",
	]
	let common = ["## Scope", d.scope, "", "## Dependencies", _section(deps), ""]
	let header = ["## Contract", "\(i.entity.kind) / \(i.entity.id)"]
	if i.origin == "engineering-intent" {
		runs:     []
		evidence: []
		let criteria = [for c in i.acceptance {
			if c.state == "pending" {"- [ ] \(c.statement)"}
			if c.state == "satisfied" {"- [x] \(c.statement)"}
			if c.state == "waived" {"- [x] \(c.statement) (waived — \(c.reason))"}
		}]
		managedBody: _lines(list.Concat([header,
			[for a in i.authority {"- \(a.role) \(a.path)"}],
			["", "## Objective", i.objective, ""], common,
			["## Acceptance", _lines(criteria), ""], end]))
	}
	if i.origin == "evidence-derived" {
		runs:     [for r in i.runs {r.ref}]
		evidence: [for e in i.evidence {e.ref}]
		managedBody: _lines(list.Concat([header,
			[i.admission.authority, "", "## Admission", i.admission.decision, ""], common,
			["## Runs", _lines(runs), "", "## Evidence", _lines(evidence), "",
				"## Resolution", d.resolutionPolicy,
				if terminal {"\(d.resolution.decision) (\(d.resolution.ref))"}, ""], end]))
	}
}
