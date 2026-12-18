@experiment(functions)

package modules

import "list"

// Bounded observations belong to the harness. "lost" means a verified
// transport loss. An unavailable probe supplies no such evidence.
#Observation: {
	invariant!: #Invariant
	fault!:     or([for key, _ in _byID[invariant].cases {key}])
	let scenario = _byID[invariant]
	actual!:   or([for _, value in scenario.cases {value}]) | or(scenario.failures) | "failed" | "unavailable"
	capture!:  "corroborates" | "indistinguishable" | "lost" | "contradicts" | "unavailable"
	detector!: "alert" | "quiet" | "unavailable"
}

_native: ["instrumentation", "transport", "detector"]
#Finding: {
	component!:  or(_native) | "controller" | "wezterm"
	invariant!:  #Invariant
	mode!:       or([for v in _outcomes {"unexpected-\(v)"}]) | "blind-spot" | "loss" | "contradiction" | "miss" | "false-positive"
	fingerprint: "\(component)/\(invariant)/\(mode)"
	if list.Contains(_native, component) {umbrella: 4}
	if !list.Contains(_native, component) {umbrella: 5}
}

#Verdict: {
	expected:    _outcome
	disposition: "inconclusive" | "pass" | "finding"
	findings:    [...#Finding]
}

#ClassifyFn: func(o: #Observation) -> #Verdict

_classify: func(o: #Observation) -> #Verdict: #Verdict & {
	let row = _byID[o.invariant]
	expected: row.cases[o.fault]
	let activated = o.fault != "presentation-stall" || o.actual == "stalled"
	let known = activated && o.actual != "unavailable" && o.capture != "unavailable" && o.detector != "unavailable"
	let violation = o.actual != expected
	let supported = o.capture == "corroborates"
	let anomaly = violation || expected == "gap-reported" || expected == "stalled"
	let gaps = {
		indistinguishable: {component: "instrumentation", mode: "blind-spot"}
		lost:              {component: "transport", mode: "loss"}
		contradicts:       {component: "instrumentation", mode: "contradiction"}
	}
	findings: [
		if known && violation && (supported || list.Contains(_native, row.component)) {
			{component: row.component, invariant: o.invariant, mode: "unexpected-\(o.actual)"}
		},
		if known && !supported {gaps[o.capture] & {invariant: o.invariant}},
		if known && supported && anomaly && o.detector == "quiet" {
			{component: "detector", invariant: o.invariant, mode: "miss"}
		},
		if known && supported && !anomaly && o.detector == "alert" {
			{component: "detector", invariant: o.invariant, mode: "false-positive"}
		},
	]
	if !known {disposition: "inconclusive"}
	if known && len(findings) == 0 {disposition: "pass"}
	if known && len(findings) > 0 {disposition: "finding"}
}
#Classify: #ClassifyFn & _classify
