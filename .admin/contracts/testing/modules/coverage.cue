@experiment(functions)

package modules

import "list"

_coverage: {
	scopes: ["offline", "integration", "nested-session"]
	states: _strategy.phases
	transitions: list.SortStrings([for from, edges in _strategy.transitions for event, to in edges {
		"\(from):\(event):\(to)"
	}])
	invariants:  [for scenario in _scenarios {scenario.id}] & list.UniqueItems()
	calibration: {detectionMinPercent: 95, falsePositiveMaxPercent: 1}
	required:    {transitionPercent: 100, invariantPercent: 100, unauthorizedMutations: 0, disclosures: 0, duplicateCandidates: 0}
	accounting: [
		"Report each scope separately. List unreachable states without removing their edges from coverage.",
		"Divide detected faults by activated faults and flagged controls by healthy controls. Preserve both sample sizes.",
		"A zero denominator is unmeasured. Calibration targets guide exploration and do not authorize promotion.",
	]
}

#Samples: {
	scope!:                 or(_coverage.scopes)
	activated!:             uint
	detected!:              uint & <=activated
	healthy!:               uint
	falsePositives!:        uint & <=healthy
	unauthorizedMutations!: uint
	disclosures!:           uint
	duplicateCandidates!:   uint
	transitions!:           [...or(_coverage.transitions)] & list.UniqueItems()
	invariants!:            [...or(_coverage.invariants)] & list.UniqueItems()
	unreachableStates!:     [...or(_coverage.states)] & list.UniqueItems()

	// An observed edge witnesses both endpoints.
	_conflicts: [] & [
		for state in unreachableStates if state == _strategy.initial {state},
		for from, edges in _strategy.transitions for event, to in edges
		if list.Contains(transitions, "\(from):\(event):\(to)")
		if list.Contains(unreachableStates, from) || list.Contains(unreachableStates, to) {event},
	]
}

#Measurement: {
	samples!: #Samples
	let s = samples
	let targets = _coverage.calibration
	let limits = _coverage.required
	missingTransitions: [for edge in _coverage.transitions if !list.Contains(s.transitions, edge) {edge}]
	missingInvariants:  [for id in _coverage.invariants if !list.Contains(s.invariants, id) {id}]
	hardRequirementsMet: len(missingTransitions) == 0 && len(missingInvariants) == 0 &&
		s.unauthorizedMutations == limits.unauthorizedMutations &&
		s.disclosures == limits.disclosures && s.duplicateCandidates == limits.duplicateCandidates

	// Retain the exact counts and compare integer products without rounding.
	if s.activated == 0 {detectionRate: null, detectionMet: null}
	if s.activated > 0 {
		detectionRate: s.detected / s.activated
		detectionMet:  s.detected*100 >= targets.detectionMinPercent*s.activated
	}
	if s.healthy == 0 {falsePositiveRate: null, falsePositiveLimitMet: null}
	if s.healthy > 0 {
		falsePositiveRate:     s.falsePositives / s.healthy
		falsePositiveLimitMet: s.falsePositives*100 <= targets.falsePositiveMaxPercent*s.healthy
	}
}

#MeasureFn: func(batch: #Samples) -> #Measurement
_measure:   func(batch: #Samples) -> #Measurement: #Measurement & {samples: batch}
#Measure:   #MeasureFn & _measure
