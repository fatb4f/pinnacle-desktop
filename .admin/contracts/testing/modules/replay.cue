@experiment(functions)

package modules

import (
	"list"
	"encoding/json"
)

_minimum: 3
_digest:  string & =~"^sha256:[0-9a-f]{64}$"
_action: or(_strategy.actions) | "connect" | "disconnect" | "reload" | "shutdown" |
	"emit" | "readback" | "enqueue" | "execute" | "write-marker" | "check-frame"

// One sanitized recipe per minimized counterexample. The immutable store
// resolves digests privately. No strings for shell commands, paths or logs.
#Replay: {
	version!:        1
	stage!:          "replay"
	scope!:          or(_coverage.scopes)
	minimized!:      true
	contractDigest!: _digest
	artifactDigest!: _digest
	evidenceRefs!:   [_digest, ..._digest] & list.UniqueItems()
	actions!:        [_action, ..._action]
	faultStep!:      uint & <len(actions)
	schedule?:       [uint, ...uint]
	original!:       #Observation
	let first = original
	attempts!: list.MinItems(1) & [...close({
		cleanStart!:  true
		observation!: #Observation & {invariant!: first.invariant, fault!: first.fault}
	})]
}

#CandidatesFn: func(recipes: [...#Replay]) -> [..._candidate]

_candidate: {
	finding:   #Finding
	scope:     or(_coverage.scopes)
	expected:  _outcome
	actual:    _outcome
	attempted: int & >0
	matched:   uint & <=attempted
	review:    "reproduced" | "intermittent"
	publish:   false
}

// Deduplicate within a run. Keep one complete recipe's counts rather than
// combining successes from different schedules or builds.
_candidates: func(recipes: [...#Replay]) -> [..._candidate]: {
	// Materialize the entire input before projecting a subset. Lazy evaluation
	// would otherwise skip unused required fields such as cleanStart.
	let rows = [for r in recipes if json.Validate(json.Marshal(r), #Replay)
	let first = #Classify(r.original)
	let repetitions = [for a in r.attempts {#Classify(a.observation)}]
	for hit in first.findings {
		finding:   hit
		scope:     r.scope
		expected:  first.expected
		actual:    r.original.actual
		attempted: len(repetitions)
		matched: len([for trial in repetitions for f in trial.findings
		if f.fingerprint == hit.fingerprint {true}])
		if matched == attempted && matched >= _minimum {review: "reproduced"}
		if matched != attempted || matched < _minimum {review: "intermittent"}
		publish: false
	}]
	let keys = [for r in rows {r.finding.fingerprint}]
	[for i, row in rows if !list.Contains(list.Slice(keys, 0, i), keys[i]) {row}]
}
#Candidates: #CandidatesFn & _candidates
