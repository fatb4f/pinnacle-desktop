@experiment(functions)

package modules

import "list"

#Readback: "present" | "absent" | "unavailable"

// A trusted fixture compares a fresh marker privately within one observation
// window. A timeout of the observer itself is unavailable, never absent.
#Observation: {
	matched!: bool
	input!:   #Readback
	pane!:    #Readback
	frame!:   #Readback
}

#Outcome: "healthy" | "input-miss" | "pane-miss" | "presentation-stall" | "inconclusive"

#AssessFn: func(sample: #Observation) -> #Outcome

// Only coherent prefixes of the input -> pane -> frame chain are decisive.
// Missing, contradictory and uncorrelated evidence all remain inconclusive.
_assess: func(sample: #Observation) -> #Outcome: {
	let key = "\(sample.matched)/\(sample.input)/\(sample.pane)/\(sample.frame)"
	let outcomes = {
		"true/present/present/present": "healthy"
		"true/present/present/absent":  "presentation-stall"
		"true/present/absent/absent":   "pane-miss"
		"true/absent/absent/absent":    "input-miss"
	}
	let known = list.Contains([for k, _ in outcomes {k}], key)
	if known {result: outcomes[key]}
	if !known {result: "inconclusive"}
}.result

#Assess: #AssessFn & _assess
