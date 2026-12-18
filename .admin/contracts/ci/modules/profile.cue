@experiment(functions)

package modules

import "list"

_slug:    string & =~"^[a-z][a-z0-9_.-]{0,63}$"
_profile: "offline" | "compositor" | "nested"
_checks:  [_slug, ..._slug] & list.UniqueItems()
#Request: {
	topic!:   _slug
	unit!:    _slug
	profile!: _profile
	checks!:  _checks
}

#Plan: {
	topic!:         _slug
	unit!:          _slug
	scope!:         "proposal" | "fragment"
	profile!:       _profile
	target!:        "offline" | "runtime"
	checks!:        _checks
	maxAgeSeconds!: 3600
	evidence!:      "pending"
	decision!:      "hold"
}

#CIProfileFn: func(request: #Request) -> #Plan
_ciProfile: func(request: #Request) -> #Plan: #Plan & {
	let baseline = [
		"cue-vet", "projection-consistency", "ownership",
		if request.profile != "offline" {
			"binary-integrity"
		},
		if request.profile != "offline" {
			"descriptor-compatibility"
		},
		if request.profile == "nested" {
			"backend-window"
		},
		if request.profile == "nested" {
			"window-lifecycle"
		},
		if request.profile == "nested" {
			"collector-drain"
		},
		if request.unit == "main" {
			"fragment-inventory"
		},
		if request.unit == "main" {
			"combined-conformance"
		},
	]
	topic: request.topic
	unit:  request.unit
	if request.unit == "main" {scope: "proposal"}
	if request.unit != "main" {scope: "fragment"}
	profile: request.profile
	if request.profile == "offline" {target: "offline"}
	if request.profile != "offline" {target: "runtime"}
	checks:        list.SortStrings(list.Concat([baseline, [for name in request.checks if !list.Contains(baseline, name) {name}]]))
	maxAgeSeconds: 3600
	evidence:      "pending"
	decision:      "hold"
}
#CIProfile: #CIProfileFn & _ciProfile
