@experiment(functions)

package modules

import (
	"list"
	"encoding/json"
)

#OID:    string & =~"^[0-9a-f]{40}$" & !~"^0+$"
#Digest: string & =~"^sha256:[0-9a-f]{64}$" & !~"^sha256:0+$"
#Nanos:  int & >0 & <=18446744073709551615

// Supplied independently before candidate execution. The head is the PR head,
// not GitHub's synthetic merge commit; tree is measured from that exact head.
#Request: {
	repository!:       string
	pr!:               int & >0
	baseRef!:          string
	base!:             #OID
	headRef!:          string
	head!:             #OID
	tree!:             #OID
	workflowRevision!: #OID
	runId!:            string & =~"^[A-Za-z0-9_-]{1,96}$"
	attempt!:          int & >0
	mode!:             "local" | "hosted" | "synthetic"
}

#Measured: {
	contractDigest!:  #Digest
	artifactDigest!:  #Digest
	toolchainDigest!: #Digest
	harnessDigest!:   #Digest
}

#Binding: {
	repository!:       string
	pr!:               int & >0
	baseRef!:          string
	base!:             #OID
	headRef!:          string
	head!:             #OID
	tree!:             #OID
	workflowRevision!: #OID
	runId!:            string & =~"^[A-Za-z0-9_-]{1,96}$"
	attempt!:          int & >0
	mode!:             "local" | "hosted" | "synthetic"
	contractDigest!:   #Digest
	artifactDigest!:   #Digest
	toolchainDigest!:  #Digest
	harnessDigest!:    #Digest
	profile!:          "schema" | "adapter" | "verification"
}

#Observation: {
	binding!: #Binding
	check!:   string & =~"^[a-z][a-z0-9_.-]{0,63}$"
	traceId!: string & =~"^[0-9a-f]{32}$" & !~"^0+$"
	spanId!:  string & =~"^[0-9a-f]{16}$" & !~"^0+$"
	startNs!: #Nanos
	endNs!:   #Nanos
	status!:  0 | 1 | 2
	passed!:  bool
}

// These are assertions by the external verifier, never parsed from candidate
// evidence. The contract cannot authenticate them; the adapter owns provenance.
#Trust: {
	discoveryComplete!:     bool
	approval!:              bool
	harnessApproved!:       bool
	observerAuthenticated!: bool
	replayFree!:            bool
	identityCurrent!:       bool
	workflowVerified!:      bool
	isolated!:              bool
	cancelled!:             bool
	observerFailed!:        bool
}

#Review: {
	target!:       #Binding
	observations!: [...#Observation]
	nowNs!:        #Nanos
	trust!:        #Trust
	measured!:     #Measured
}

#EvidenceResult: {
	consistent!: bool
	reasons!:    [...string]
	required!:   [...string]
}

_request: func(binding: #Binding) -> #Request: {
	repository:       binding.repository
	pr:               binding.pr
	baseRef:          binding.baseRef
	base:             binding.base
	headRef:          binding.headRef
	head:             binding.head
	tree:             binding.tree
	workflowRevision: binding.workflowRevision
	runId:            binding.runId
	attempt:          binding.attempt
	mode:             binding.mode
}

#EvidenceCheckFn: func(review: #Review) -> #EvidenceResult
_evidence: func(review: #Review) -> #EvidenceResult: {
	// Force all required fields before deriving any result.
	if json.Validate(json.Marshal(review), #Review) {
		let target = review.target
		let request = _request(target)
		let profile = #Select(request)
		let checks = [for observation in review.observations {observation.check}]
		let ids = [for observation in review.observations {"\(observation.traceId)/\(observation.spanId)"}]
		required: [for check in profile.checks {check.name}]
		reasons: [
			if target.profile != profile.name {"profile-mismatch"},
			for name, value in review.measured if value != target[name] {"measured-mismatch:\(name)"},
			for check in required if !list.Contains(checks, check) {"missing:\(check)"},
			if !list.UniqueItems(checks) {"duplicate-check"},
			if !list.UniqueItems(ids) {"duplicate-span"},
			for observation in review.observations if !list.Contains(required, observation.check) {"unexpected:\(observation.check)"},
			for observation in review.observations if observation.binding != target {"wrong-binding:\(observation.check)"},
			for observation in review.observations if observation.endNs < observation.startNs || observation.endNs > review.nowNs {"invalid-time:\(observation.check)"},
			for observation in review.observations if review.nowNs-observation.startNs > 3600*1000000000 {"stale:\(observation.check)"},
			for observation in review.observations if observation.status != 1 || !observation.passed {"failed:\(observation.check)"},
		]
		consistent: len(reasons) == 0
	}
}
#EvidenceCheck: #EvidenceCheckFn & _evidence

#Verdict: {
	decision!:      "eligible" | "hold"
	pilotDecision!: "hold"
	reasons!:       [...string]
	required!:      [...string]
}

#EvaluateFn: func(review: #Review) -> #Verdict
_evaluate: func(review: #Review) -> #Verdict: {
	let evidence = #EvidenceCheck(review)
	let request = _request(review.target)
	let profile = #Select(request)
	required: evidence.required
	reasons: [
		for reason in evidence.reasons {reason},
		if !profile.enabled {"profile-pending"},
		if review.target.mode != "hosted" {"hosted-execution-unverified"},
		if !review.trust.discoveryComplete {"discovery-incomplete"},
		if !review.trust.approval {"independent-approval-missing"},
		if !review.trust.harnessApproved {"harness-approval-missing"},
		if !review.trust.observerAuthenticated {"observer-trust-anchor-missing"},
		if !review.trust.replayFree {"replay-not-excluded"},
		if !review.trust.identityCurrent {"candidate-identity-unconfirmed"},
		if !review.trust.workflowVerified {"workflow-provenance-unverified"},
		if !review.trust.isolated {"candidate-isolation-unverified"},
		if review.trust.cancelled {"run-cancelled"},
		if review.trust.observerFailed {"observer-failed"},
	]
	if len(reasons) == 0 {decision: "eligible"}
	if len(reasons) > 0 {decision: "hold"}
	pilotDecision: "hold"
}
#Evaluate: #EvaluateFn & _evaluate
