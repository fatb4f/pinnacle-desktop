@experiment(functions)

package modules

import (
	"encoding/json"
	"list"
)

// Applicable proof obligations. Reuse only immutable inputs keyed by the
// entire dependency closure. Observations always belong to a fresh attempt.
requirements: {
	extraction:    ["source", "extractor", "facts"]
	compatibility: ["descriptor", "field", "method", "binary"]
	semantics:     ["input", "expected", "actual"]
	operations:    ["precondition", "operation", "permitted-effects", "prohibited-effects"]
	projection:    ["generator", "input-digest", "output-digest"]
	adversarial:   ["mutation", "control", "invariant"]
	execution:     ["correlation", "input", "decode", "reason", "dispatches"]
	qualification: ["binding", "freshness", "coverage", "discrepancies", "verdict"]
}

_policy:      {checks: ["control", "probe", "independent-readback"], maxAgeSeconds: 300}
_result:      "pass" | "fail" | "inconclusive"
_correlation: string & =~"^[a-zA-Z0-9_-]+$"
_channels:    ["instrumentation", "transport", "detector"]

// An independent normalizer authenticates the source and records the actual
// bytes and effects. Absent measurements must never acquire success defaults.
#Observation: {
	binding!:     #Binding
	role!:        "control" | "probe"
	input!:       string
	correlation!: _correlation
	at!:          int & >0
	decode:       *"unknown" | "accept" | "reject"
	reason:       *"unknown" | "none" | "integer-out-of-range" | "other"
	dispatches:   *"unknown" | (int & >=0)
	for key in _channels {(key): *"inconclusive" | _result}
}

#Review: {
	target!:       #Binding & {codec!: "serde-json"}
	correlations!: {control!: _correlation, probe!: _correlation}
	start!:        int & >0
	now!:          int & >=start
	observations!: [...#Observation]
}

#Verdict: {
	behavior: _result
	for key in _channels {(key): _result}
	verdict:    _result
	gaps:       [...string]
	violations: [...string]
	promotion:  "hold"
	authorized: false
}

#EvaluateFn: func(review: #Review) -> #Verdict

_evaluate: func(review: #Review) -> #Verdict: #Verdict & {
	if json.Validate(json.Marshal(review), #Review) {
		let rows = review.observations
		let expected = {
			control: #Expect(pair.control.window_id)
			probe:   #Expect(pair.probe.window_id)
		}
		let invalid = [
			if !list.UniqueItems([for o in rows {o.role}]) {"pair"},
			if review.correlations.control == review.correlations.probe {"duplicate-correlation"},
			for o in rows if o.correlation != review.correlations[o.role] {"\(o.role)-correlation"},
			for o in rows if o.binding != review.target {"\(o.role)-binding"},
			for o in rows if o.input != pair.inputs[o.role] {"\(o.role)-input"},
			for o in rows if o.at < review.start || o.at > review.now || review.now-o.at > _policy.maxAgeSeconds {"\(o.role)-time"},
		]

		// Contradictory identities invalidate the batch. A lone authenticated
		// observation can establish a violation but can never establish a pass.
		let bound = len(invalid) == 0
		let complete = len(rows) == 2
		let missing = [for o in rows for key in ["decode", "reason", "dispatches"] if o[key] == "unknown" {"\(o.role)-\(key)"}]
		let faults = [for o in rows if bound for key, want in {
			decode:     expected[o.role].meaning.decode
			reason:     expected[o.role].meaning.reason
			dispatches: expected[o.role].dispatches
		} if o[key] != "unknown" && o[key] != want {"\(o.role)-\(key)"}]
		let channels = {for key in _channels {
			let outcomes = [for o in rows {o[key]}]
			(key): {
				if !bound {"inconclusive"}
				if bound && list.Contains(outcomes, "fail") {"fail"}
				if bound && !list.Contains(outcomes, "fail") {
					if !complete || list.Contains(outcomes, "inconclusive") {"inconclusive"}
					if complete && !list.Contains(outcomes, "inconclusive") {"pass"}
				}
			}
		}}
		for key, result in channels {(key): result}
		gaps:       list.Concat([invalid, [if !complete {"incomplete-pair"}], missing, [for key, v in channels if v == "inconclusive" {key}]])
		violations: list.Concat([faults, [for key, v in channels if v == "fail" {key}]])
		if len(faults) > 0 {behavior: "fail"}
		if len(faults) == 0 {
			if !bound || !complete || len(missing) > 0 {behavior: "inconclusive"}
			if bound && complete && len(missing) == 0 {behavior: "pass"}
		}
		if len(violations) > 0 {verdict: "fail"}
		if len(violations) == 0 {
			if len(gaps) > 0 {verdict: "inconclusive"}
			if len(gaps) == 0 {verdict: "pass"}
		}
	}
}

#Evaluate: #EvaluateFn & _evaluate
