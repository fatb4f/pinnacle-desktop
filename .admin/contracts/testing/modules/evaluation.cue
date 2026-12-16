@experiment(functions)

package modules

// Executable examples travel with the plan. Their expected destinations are
// fixed independently of the classifier so accidental rerouting fails vet.
_examples: [
	{input: {invariant: "focus-confirmed", fault: "healthy", actual: "applied", capture: "corroborates", detector: "quiet"}, want: "pass", routes: []},
	{input: {invariant: "target-revalidated", fault: "stale-epoch", actual: "denied", capture: "corroborates", detector: "quiet"}, want: "pass", routes: []},
	{input: {invariant: "focus-confirmed", fault: "healthy", actual: "wrong-target", capture: "corroborates", detector: "alert"}, want: "finding", routes: [5]},
	{input: {invariant: "focus-confirmed", fault: "healthy", actual: "wrong-target", capture: "corroborates", detector: "quiet"}, want: "finding", routes: [5, 4]},
	{input: {invariant: "frame-presented", fault: "presentation-stall", actual: "stalled", capture: "indistinguishable", detector: "quiet"}, want: "finding", routes: [4]},
	{input: {invariant: "frame-presented", fault: "presentation-stall", actual: "presented", capture: "corroborates", detector: "quiet"}, want: "inconclusive", routes: []},
	{input: {invariant: "focus-confirmed", fault: "healthy", actual: "unavailable", capture: "lost", detector: "alert"}, want: "inconclusive", routes: []},
]

evaluation: {
	scope:        "synthetic-reference-only"
	admission:    _strategy.counts
	presentation: _example.verdict
	cases: [for example in _examples {
		input:  #Observation & example.input
		result: #Classify(input) & {disposition: example.want}
		routes: example.routes & [for hit in result.findings {hit.umbrella}]
	}]
}
