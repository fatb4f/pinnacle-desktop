@experiment(functions)

package modules

import (
	"encoding/json"
	"strings"
)

#AtLimit:  {kind!: _focusKind, window_id!: _windowID & 4294967295}
#Overflow: {kind!: _focusKind, window_id!: 4294967296}

#OverflowOfFn: func(control: #AtLimit) -> #Overflow

_overflowOf: func(control: #AtLimit) -> #Overflow: {
	kind:      control.kind
	window_id: control.window_id + 1
}

#OverflowOf: #OverflowOfFn & _overflowOf

pair: {
	invariant: "window_id must fit an unsigned 32-bit integer"
	mutation:  "increment-at-uint32-limit"
	control:   #AtLimit & #Event & {kind: "window.focused", window_id: 4294967295}
	probe:     #OverflowOf(control)
	inputs: {
		control: json.Marshal(pair.control)
		probe:   json.Marshal(pair.probe)
	}
}

// These are inputs to the validators. Never unify a malformed vector with
// the contract it challenges. The offline runner owns the independent oracle.
_gitFields:    ["head", "base", "tree", "source"]
_digestFields: ["descriptor", "contract", "artifact", "toolchain", "closure"]
_zero:         func(width: 40 | 64) -> string: strings.Repeat("0", width)

_task: func(check: string, profile: string) -> string: "- [ ] Verify `\(check)` in the \(profile) profile against the reviewed candidate."
_assignment: func(tasks: [...string], labels: [...string]) -> {
	body: string
	tags: [...string]
}: {body: strings.Join(tasks, "\n"), tags: labels}

// Model both destinations on issue #72 with a synthetic, non-null revision.
_revision: strings.Repeat("a", 40)
_linkCases: func(label: string, path: string) -> {[string]: string}: {
	let url = "https://github.com/fatb4f/pinnacle-desktop/blob/\(_revision)/\(path)"
	let other = strings.Replace(url, "evidence.cue", "operations.cue", 1)
	let link = "[\(label)](\(url))"
	let wrong = "[\(label)](\(url).txt)"
	exact:       link
	suffix:      wrong
	stale:       strings.Replace(link, _revision, strings.Repeat("b", 40), 1)
	repository:  strings.Replace(link, "fatb4f/", "another/", 1)
	file:        "[\(label)](\(other))"
	query:       "[\(label)](\(url)?raw=true)"
	bare:        url
	misleading:  "[\(url)](https://example.org/other)"
	duplicate:   "\(link) · \(link)"
	conflict:    "\(wrong) · \(link)"
	comment:     "\(wrong) <!-- \(link) -->"
	decoy:       "\(wrong) · [Other](\(url))"
	fenced:      "```\n\(link)\n```"
	bullet:      "\(link)\n- \(wrong)."
	nested:      "\(link)\n- Other references\n    - \(wrong)"
	tabbed:      "\(link)\n- Other references\n\t- \(wrong)"
	interrupted: strings.Replace(link, "blob/", "blob/<!-- gap -->", 1)
}

_counterexamples: {
	zeros: {
		for key in _gitFields {(key): _zero(40)}
		for key in _digestFields {(key): "sha256:\(_zero(64))"}
	}
	events: {
		valid:     pair.control
		noKind:    {window_id: pair.control.window_id}
		noID:      {kind: pair.control.kind}
		otherKind: {kind: "window.created", window_id: pair.control.window_id}
		badKind:   {kind: "unknown", window_id: pair.control.window_id}
		camelCase: {kind: pair.control.kind, windowId: pair.control.window_id}
		overflow:  pair.probe
	}
	assignments: {
		let check = _task("bound-verdict", "offline")
		let wrong = _task("wrong-check", "offline")
		let labels = ["profile:offline"]
		valid:        _assignment([check], labels)
		missing:      _assignment([], labels)
		renamed:      _assignment([wrong], labels)
		additional:   _assignment([check, wrong], labels)
		spaced:       _assignment([check, strings.Replace(wrong, "- ", "-  ", 1)], labels)
		nested:       _assignment([check, "    \(wrong)"], labels)
		tabbed:       _assignment([check, "\t\(wrong)"], labels)
		subheading:   _assignment([check, "### Additional", wrong], labels)
		duplicate:    _assignment([check, check], labels)
		wrongProfile: _assignment([_task("bound-verdict", "nested")], labels)
		noProfile:    _assignment([_task("bound-verdict", "")], labels)
		missingLabel: _assignment([check], [])
		wrongLabel:   _assignment([check], ["profile:nested"])
		conflicting:  _assignment([check], ["profile:offline", "profile:nested"])
		unrelated:    _assignment([check], ["profile:offline", "documentation"])
	}
	links: {
		let path = ".admin/contracts/conformance/modules/evidence.cue"
		source:      _linkCases("`\(path)`", path)
		declaration: _linkCases("Implementation declaration", ".admin/contracts/implementation/conformance/evidence.cue")
	}
}
