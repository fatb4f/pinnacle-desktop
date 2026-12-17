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
_verify:              func(r: #Request) -> bool: #ValidateDiscovery(r) && #ValidateIdentity(r) && len(r.snapshot.forward) == len(edges) && len(r.snapshot.reverse) == len(edges) && len([for e in edges if !list.Contains(r.snapshot.forward, e) || !list.Contains(r.snapshot.reverse, e) {e}]) == 0
#VerifyConvergence:   #VerifyConvergenceFn & _verify

_review: {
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
	reasons: [
		for reason in gate.reasons {reason},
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
