@experiment(functions)

package modules

import "list"

#Verdict: {
	target:    #Binding
	signature: #Definition
	policy:    #PromotionPolicy
	reasons:   [...string]
	if len(reasons) == 0 {decision: "eligible"}
	if len(reasons) > 0 {decision: "hold"}
}

#GateFn: func(spec: #Module, review: #Review) -> #Verdict

// Resolve the policy from the public function. A missing policy is invalid.
// Every span is checked, including surplus, duplicate and failed observations.
_gate: func(spec: #Module, review: #Review) -> #Verdict: #Verdict & {
	let t = review.target
	let entry = #Resolve(spec, t.symbol) & {kind: "function"}
	let checks = [for s in review.spans {s.check}]
	let ids = [for s in review.spans {"\(s.traceId)/\(s.spanId)"}]
	target:    t
	signature: entry.signature
	policy:    entry.promotion
	reasons: [
		if t.packageName != spec.packageName {"package-mismatch"},
		if t.contractDigest != review.measured.contractDigest {"contract-drift"},
		if t.artifactDigest != review.measured.artifactDigest {"artifact-drift"},
		for c in policy.checks if !list.Contains(checks, c) {"missing:\(c)"},
		if !list.UniqueItems(checks) {"duplicate-check"},
		if !list.UniqueItems(ids) {"duplicate-span"},
		for s in review.spans if !list.Contains(policy.checks, s.check) {"unexpected:\(s.check)"},
		for s in review.spans if s.binding != t {"wrong-binding:\(s.check)"},
		for s in review.spans if s.endNs < s.startNs || s.endNs > review.nowNs {"invalid-time:\(s.check)"},
		for s in review.spans if review.nowNs-s.startNs > policy.maxAgeSeconds*1000000000 {"stale:\(s.check)"},
		for s in review.spans if s.status != 1 || !s.passed {"failed:\(s.check)"},
	]
}

#Gate: #GateFn & _gate
