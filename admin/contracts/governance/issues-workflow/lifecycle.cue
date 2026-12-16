@experiment(functions)
package issues

import (
	"list"
	"strings"
)

// Keep unknown labels under user control, including unrelated umbrella labels.
_select: func(xs: [...string], keep: func(x: string) -> bool) -> [...string]: [
	for x in xs if keep(x) {x}
]
_managed: func(x: string) -> bool: {
	let ns = trackerProtocol.managedLabels
	x == ns.ownershipMarker ||
		len([for p in ns.prefixes if strings.HasPrefix(x, p) {p}]) > 0 ||
		len([for _, r in #Routes if x == r.label {x}]) > 0
}
_minus: func(xs: [...string], ys: [...string]) -> [...string]: _select(xs, func(x: string) -> bool: !list.Contains(ys, x))

_blockers: func(req: #Request, p: #Projection) -> [...string]: [
	if req.desired.issue.origin == "engineering-intent" if !list.UniqueItems([for c in req.desired.issue.acceptance {c.id}]) {"duplicate-criterion"},
	if req.desired.issue.dependencies != _|_ for dep in req.desired.issue.dependencies if dep.key == req.desired.issue.key {"self-dependency"},
	if !req.observed.complete {"incomplete-snapshot"},
	if len(req.observed.matches) > 1 {"ambiguous-identity"},
	if req.desired.role == "umbrella" && p.state == "closed" {"umbrella-must-stay-open"},
	if req.desired.role == "umbrella" && len(req.observed.parents) != 0 {"unexpected-parent"},
	if req.desired.role == "child" && len(req.observed.parents) != 1 {"missing-or-ambiguous-parent"},
	for parent in req.observed.parents if parent.key != p.parentKey || parent.state != "open" {"invalid-parent"},
	if p.state == "closed" && len(req.observed.matches) == 0 {"missing-terminal-target"},
	if req.desired.issue.origin == "engineering-intent" for c in req.desired.issue.acceptance if p.state == "closed" && c.state == "pending" {"pending-acceptance/\(c.id)"},
	for m in req.observed.matches if m.key != p.key {"wrong-identity"},
	for m in req.observed.matches if m.parentKey != null && m.parentKey != p.parentKey {"parent-conflict"},
	for m in req.observed.matches for parent in req.observed.parents if parent.number == m.number {"self-parent"},
	for m in req.observed.matches if len(_minus(m.runs, p.runs))+len(_minus(m.evidence, p.evidence)) > 0 {"evidence-loss"},
]
_reconcile: func(req: #Request, p: #Projection) -> #Plan: {
	let s = req.observed
	let d = req.desired
	let reasons = _blockers(req, p)
	key:      p.key
	blockers: reasons
	if len(reasons) > 0 {action: "no-op"}
	if len(reasons) == 0 {
		if d.role == "child" {parent: s.parents[0].number}
		if len(s.matches) == 0 {
			action: "create"
			write:  {title: p.title, managedBody: p.managedBody, state: p.state, addLabels: p.labels, removeLabels: []}
		}
		if len(s.matches) == 1 {
			let m = s.matches[0]
			target: m.number
			let old = _select(m.labels, _managed)
			let add = _minus(p.labels, old)
			let remove = _minus(old, p.labels)
			let transition = p.state != m.state
			let appended = len(_minus(p.evidence, m.evidence))+len(_minus(p.runs, m.runs)) > 0
			let drift = len(add)+len(remove) > 0 || m.title != p.title || m.managedBody != p.managedBody || m.parentKey != p.parentKey
			if transition || drift || appended {
				write: {title: p.title, managedBody: p.managedBody, state: p.state, addLabels: add, removeLabels: remove}
			}
			if transition {
				if p.state == "open" {action: "reopen"}
				if d.issue.state == "done" {action: "resolve"}
				if d.issue.state == "suppressed" {action: "suppress"}
			}
			if !transition {
				if appended {action: "append-evidence"}
				if !appended && drift {action: "update"}
				if !appended && !drift {action: "no-op"}
			}
		}
	}
}
