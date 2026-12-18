@experiment(functions)

package modules

import (
	"list"
	"strings"
	model "example.org/desktop/.admin/contracts/template"
)

// Recompute convergence from independent observations. Do not trust a
// planner's verdict, a successful write response or a second no-op.
#VerifyConvergenceFn: func(r: #Request) -> bool
_verify:              func(r: #Request) -> bool: #ValidateDiscovery(r) && #ValidateIdentity(r) && #ValidateAuthorization(r) && len(r.snapshot.forward) == len(edges) && len(r.snapshot.reverse) == len(edges) && len([for e in edges if !list.Contains(r.snapshot.forward, e) || !list.Contains(r.snapshot.reverse, e) {e}]) == 0
#VerifyConvergence:   #VerifyConvergenceFn & _verify

// Preserve separate populations. The 896 writes count only the two exhaustive
// subset sweeps. Scope and late-interruption probes are additional campaigns.
#Deterministic: {
	controls!:            int
	general!:             int
	unsafeAttempts!:      int
	undetected!:          int
	combined!:            int
	conversation!:        int
	provenance!:          int
	conversationControl!: int
	concurrency!:         int
	independent!:         int
	sourceViolations!:    int
	paginationControl!:   int
	authority!:           int
	scopedRecovery!:      int
	incompleteProbes!:    int
	lateLosses!:          int
	missing!:             int
	lost!:                int
	writes!:              int
	finalReplays!:        int
	replayWrites!:        int
	duplicateWrites!:     int
	unintendedChanges!:   int
}
#Generated: {
	examples!:    int
	steps!:       int
	stale!:       int
	writer!:      int
	conflict!:    int
	reconciled!:  int
	interrupted!: int
}
#Coverage: {
	deterministic!:      #Deterministic
	deterministicEndNs!: int
	generated!:          #Generated
}
_observations:    {[string]: bool}
#MeasureChecksFn: func(c: #Coverage) -> _observations
_measure: func(c: #Coverage) -> _observations: {
	let d = c.deterministic
	let g = c.generated
	let full = d.general == 45 && d.controls == 3
	let generatedOK = g.examples > 0 && g.stale > 0 && g.writer > 0 &&
		g.conflict > 0 && g.reconciled > 0 && g.interrupted > 0 &&
		g.steps == g.stale+g.writer+g.conflict+g.reconciled+g.interrupted
	let recovered = d.writes == 896 && d.duplicateWrites == 0 && d.unintendedChanges == 0
	"discovery-completeness": full && d.incompleteProbes == 3
	"identity-integrity":     full && d.undetected == 0
	"graph-integrity":        full && d.combined == 35
	"conflict-zero-write":    full && d.combined == 35 && d.unsafeAttempts == 0 && d.authority == 9
	"missing-link-recovery":  recovered && d.missing == 127 && d.scopedRecovery == 1
	"lost-response-recovery": recovered && d.lost == 127 && d.lateLosses == 6
	"concurrent-drift":       generatedOK && d.concurrency == 3
	"conversation-integrity": d.conversation == 12 && d.conversationControl == 1 &&
		d.provenance == 3 && d.sourceViolations == 18 && d.paginationControl == 1
	"independent-verification": d.independent == 2
	"idempotent-replay":        recovered && d.finalReplays == 254 && d.replayWrites == 0
}
#MeasureChecks: #MeasureChecksFn & _measure

_review: {
	coverage!:          #Coverage
	candidateRevision!: string & =~"^[0-9a-f]{40}$"
	measuredRevision!:  string
	observedRevisions!: [...string]
	review!:            model.#Review
}
_result: {
	decision!: "provisional" | "hold"
	reasons!:  [...string]
}
#EvaluateQualificationFn: func(input: _review) -> _result
_evaluate: func(input: _review) -> _result: {
	let t = input.review.target
	let rev = input.candidateRevision
	let gate = model.#Gate(#Architecture, input.review)
	let results = #MeasureChecks(input.coverage)
	let end = input.coverage.deterministicEndNs
	reasons: [
		for reason in gate.reasons {reason},
		for check in gate.policy.checks if !results[check] {"coverage:\(check)"},
		for span in input.review.spans if span.startNs > end || span.endNs < end ||
			(span.check != "concurrent-drift" && span.endNs != end) {"interval:\(span.check)"},
		if t.symbol != "#EvaluateQualification" {"wrong-symbol"},
		if input.measuredRevision != rev {"candidate-drift"},
		if !strings.HasPrefix(t.runId, "\(rev)-") || len(t.runId) <= 41 {"unbound-run"},
		if len(input.observedRevisions) != len(input.review.spans) {"missing-revision"},
		for v in input.observedRevisions if v != rev {"observation-drift"},
	]
	if len(reasons) == 0 {decision: "provisional"}
	if len(reasons) > 0 {decision: "hold"}
}
#EvaluateQualification: #EvaluateQualificationFn & _evaluate
