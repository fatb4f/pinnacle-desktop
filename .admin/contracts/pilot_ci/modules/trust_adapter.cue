@experiment(functions)

package modules

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"list"
)

// Private, independently supplied policy. Principal fingerprints identify
// authenticated subjects, including their trust domain. Empty lists grant
// nothing. No key, credential or deployed identity lives in this module.
#TrustPolicy: {
	candidateReviewers!: [...#Digest]
	harnessReviewers!:   [...#Digest]
	observers!:          [...#Digest]
	attestors!:          [...#Digest]
	ledgers!:            [...#Digest]
}

// These facts come from independent, complete readback. Never project them
// from the candidate archive, a previous verdict or the execution job.
#TrustSnapshot: {
	readNs!:   #Nanos
	platform!: #PlatformFacts
}

#PlatformFacts: {
	target!:             #Binding
	activatedNs!:        #Nanos
	candidateApprovals!: [...#CandidateApproval]
	harnessApprovals!:   [...#HarnessApproval]
	discoveryComplete!:  bool
	identityCurrent!:    bool
	workflowVerified!:   bool
	cancelled!:          bool
	observerFailed!:     bool
	candidateAuthors!:   [...#Digest]
	harnessAuthors!:     [...#Digest]
	imageDigest!:        #Digest
	archiveDigest!:      #Digest
}

#EffectiveReview: {
	reviewer!:   #Digest
	state!:      "approved" | "dismissed" | "superseded" | "rejected" | "unknown"
	reviewedNs!: #Nanos
}

#CandidateApproval: {
	review!:     #EffectiveReview
	repository!: string
	pr!:         int & >0
	head!:       #OID
	base!:       #OID
	tree!:       #OID
}

#HarnessApproval: {
	head!:             #OID
	base!:             #OID
	review!:           #EffectiveReview
	repository!:       string
	workflowRevision!: #OID
	harnessDigest!:    #Digest
	workflowPath!:     string
}

// A verified statement over the measured run and the ordered normalized
// observation tuples. Signature and issuer checks are external obligations.
#ObserverProof: {
	signer!:             #Digest
	target!:             #Binding
	archiveDigest!:      #Digest
	imageDigest!:        #Digest
	observationsDigest!: #Digest
	issuedNs!:           #Nanos
	expiresNs!:          #Nanos
}

#IsolationCheck: {
	freshContainer!:      bool
	privateTmpfs!:        bool
	noHostSockets!:       bool
	noHostSecrets!:       bool
	check!:               string
	scratchExecutable!:   bool
	scratchNosuid!:       bool
	scratchNodev!:        bool
	scratchMiB!:          int
	sourceReadOnly!:      bool
	gitReadOnly!:         bool
	rootReadOnly!:        bool
	networkDisabled!:     bool
	capabilitiesDropped!: bool
	noNewPrivileges!:     bool
	uid!:                 int
	gid!:                 int
	pidsLimit!:           int
	memoryMiB!:           int
	cpus!:                int
}

// Observed runtime state, in profile order. Command-line flags are insufficient.
#IsolationProof: {
	observationsDigest!: #Digest
	signer!:             #Digest
	target!:             #Binding
	imageDigest!:        #Digest
	issuedNs!:           #Nanos
	expiresNs!:          #Nanos
	checks!:             [...#IsolationCheck]
}

#TrustRequest: {
	target!:          #Binding
	measured!:        #Measured
	observations!:    [...#Observation]
	nowNs!:           #Nanos
	nonce!:           #Digest
	policy!:          #TrustPolicy
	snapshot!:        #TrustSnapshot
	observerProofs!:  [...#ObserverProof]
	isolationProofs!: [...#IsolationProof]
}

#ReplayClaim: {
	contextDigest!:      #Digest
	ledger!:             #Digest
	nonce!:              #Digest
	requestedNs!:        #Nanos
	target!:             #Binding
	archiveDigest!:      #Digest
	imageDigest!:        #Digest
	observationsDigest!: #Digest
	keys!:               [...string]
}

#TrustPlan: {
	verdict!: #Verdict
	claims!:  [...#ReplayClaim]
}

#ReplayReceipt: {
	ledger!:      #Digest
	claim!:       #ReplayClaim
	outcome!:     "committed" | "conflict" | "unavailable" | "partial" | "unknown"
	atomic!:      bool
	durable!:     bool
	respondedNs!: #Nanos
}

#TrustResolution: {
	confirmed!: #TrustSnapshot
	request!:   #TrustRequest
	nowNs!:     #Nanos
	receipts!:  [...#ReplayReceipt]
}

_sha: func(s: string) -> string: hex.Encode(sha256.Sum256(s))

// All bindings must equal the target under #Evaluate. Arrays keep the hash
// independent of JSON object member order and preserve exact nanoseconds.
_observationsDigest: func(r: #TrustRequest) -> #Digest: "sha256:" + _sha(json.Marshal([
	for o in r.observations {[o.check, o.traceId, o.spanId, o.startNs, o.endNs, o.status, o.passed]},
]))

_approved: func(v: #EffectiveReview, authorized: [...#Digest], authors: [...#Digest], by: #Nanos) -> bool: (
	v.state == "approved" && v.reviewedNs <= by &&
		list.Contains(authorized, v.reviewer) && !list.Contains(authors, v.reviewer))

_current: func(r: #TrustRequest, issued: #Nanos, expires: #Nanos, now: #Nanos) -> bool: (
	issued <= now && now < expires &&
		len([for o in r.observations if o.endNs > issued {o.check}]) == 0)

_trustReview: func(r: #TrustRequest, snapshot: #TrustSnapshot, clock: #Nanos, consumed: bool) -> #Review: {
	let b = r.target
	let p = snapshot.platform
	let current = p.target == b && snapshot.readNs <= clock && p.activatedNs <= snapshot.readNs && len([
		for o in r.observations if o.endNs > snapshot.readNs || o.startNs < p.activatedNs {o.check},
	]) == 0
	let a = r.policy
	let profile = #Select(_request(b))
	let authors = list.Concat([p.candidateAuthors, p.harnessAuthors])
	let expected = [for c in profile.checks {
		freshContainer:      true
		privateTmpfs:        true
		noHostSockets:       true
		noHostSecrets:       true
		check:               c.name
		scratchExecutable:   c.scratchExecutable
		scratchNosuid:       true
		scratchNodev:        true
		scratchMiB:          256
		sourceReadOnly:      true
		gitReadOnly:         true
		rootReadOnly:        true
		networkDisabled:     true
		capabilitiesDropped: true
		noNewPrivileges:     true
		uid:                 65534
		gid:                 65534
		pidsLimit:           256
		memoryMiB:           2048
		cpus:                2
	}]
	target:       b
	measured:     r.measured
	observations: r.observations
	nowNs:        clock
	trust: {
		discoveryComplete: p.discoveryComplete
		identityCurrent:   p.identityCurrent && current
		workflowVerified:  p.workflowVerified
		cancelled:         p.cancelled
		observerFailed:    p.observerFailed
		approval: len(p.candidateApprovals) == 1 && len([
			for v in p.candidateApprovals
			if len(p.candidateAuthors) > 0 && _approved(v.review, a.candidateReviewers, authors, snapshot.readNs)
			if v.repository == b.repository && v.pr == b.pr && v.head == b.head && v.base == b.base && v.tree == b.tree {true},
		]) == 1
		harnessApproved: len(p.harnessApprovals) == 1 && len([
			for v in p.harnessApprovals
			if len(p.harnessAuthors) > 0 && _approved(v.review, a.harnessReviewers, authors, p.activatedNs)
			if v.head == b.head && v.base == b.base
			if v.repository == b.repository && v.workflowRevision == b.workflowRevision && v.harnessDigest == b.harnessDigest
			if v.workflowPath == ".github/workflows/pilot-hosted.yml" {true},
		]) == 1
		observerAuthenticated: len(r.observerProofs) == 1 && len([
			for v in r.observerProofs
			if list.Contains(a.observers, v.signer) && !list.Contains(authors, v.signer)
			if _current(r, v.issuedNs, v.expiresNs, clock)
			if v.target == b && v.archiveDigest == p.archiveDigest && v.imageDigest == p.imageDigest
			if v.observationsDigest == _observationsDigest(r) {true},
		]) == 1
		isolated: len(r.isolationProofs) == 1 && len([
			for v in r.isolationProofs
			if list.Contains(a.attestors, v.signer) && !list.Contains(authors, v.signer)
			if !list.Contains([for o in r.observerProofs {o.signer}], v.signer)
			if _current(r, v.issuedNs, v.expiresNs, clock)
			if v.target == b && v.imageDigest == p.imageDigest && v.checks == expected
			if v.observationsDigest == _observationsDigest(r) {true},
		]) == 1
		replayFree: consumed
	}
}

// Bind all variable trust inputs left after preflight. The target, archive,
// image and observations are already explicit claim fields. All other accepted
// values are fixed by the selected profile, successful gates and target.
_contextDigest: func(r: #TrustRequest) -> #Digest: "sha256:" + _sha(json.Marshal([
	"pilot-trust-v1",
	r.policy.candidateReviewers, r.policy.harnessReviewers, r.policy.observers,
	r.policy.attestors, r.policy.ledgers,
	r.snapshot.readNs, r.snapshot.platform.activatedNs,
	r.snapshot.platform.candidateAuthors, r.snapshot.platform.harnessAuthors,
	[for v in r.snapshot.platform.candidateApprovals {[v.review.reviewer, v.review.reviewedNs]}],
	[for v in r.snapshot.platform.harnessApprovals {[v.review.reviewer, v.review.reviewedNs]}],
	[for v in r.observerProofs {[v.signer, v.issuedNs, v.expiresNs]}],
	[for v in r.isolationProofs {[v.signer, v.issuedNs, v.expiresNs]}],
]))

// Match verify.ReplayLedger.keys byte for byte. The repository is fixed by
// #Select and the remaining fields are restricted to ASCII tokens or integers.
// A new attempt changes the run key, never the repository-scoped span keys.
_claim: func(r: #TrustRequest, authority: #Digest) -> #ReplayClaim: {
	contextDigest: _contextDigest(r)
	ledger:        authority
	let b = r.target
	let run = "{\"attempt\": \(b.attempt), \"repository\": \"\(b.repository)\", \"runId\": \"\(b.runId)\", \"workflowRevision\": \"\(b.workflowRevision)\"}"
	nonce:              r.nonce
	requestedNs:        r.nowNs
	target:             b
	archiveDigest:      r.snapshot.platform.archiveDigest
	imageDigest:        r.snapshot.platform.imageDigest
	observationsDigest: _observationsDigest(r)
	keys: [
		"run:" + _sha(run),
		for o in r.observations {"span:" + _sha("\(b.repository):\(o.traceId):\(o.spanId)")},
	]
}

// Planning is pure. Return at most one complete transaction, never an admission.
#PlanTrustFn: func(request: #TrustRequest) -> #TrustPlan
_planTrust: func(request: #TrustRequest) -> #TrustPlan: {
	if json.Validate(json.Marshal(request), #TrustRequest) {
		verdict: #Evaluate(_trustReview(request, request.snapshot, request.nowNs, false))
		claims: [
			if verdict.reasons == ["replay-not-excluded"] && len(request.policy.ledgers) == 1
			for ledger in request.policy.ledgers
			if !list.Contains(request.snapshot.platform.candidateAuthors, ledger)
			if !list.Contains(request.snapshot.platform.harnessAuthors, ledger) {_claim(request, ledger)},
		]
	}
}
#PlanTrust: #PlanTrustFn & _planTrust

// The commissioned caller supplies only the authenticated response to this
// invocation's single atomic insert. Lost responses and retries stay on hold.
#ResolveTrustFn: func(resolution: #TrustResolution) -> #Verdict
_resolveTrust: func(resolution: #TrustResolution) -> #Verdict: {
	if json.Validate(json.Marshal(resolution), #TrustResolution) {
		let r = resolution.request
		let plan = #PlanTrust(r)
		let accepted = [
			for v in resolution.receipts
			if v.claim.ledger == v.ledger && resolution.confirmed.platform == r.snapshot.platform
			if plan.claims == [v.claim] && v.outcome == "committed" && v.atomic && v.durable
			if r.nowNs < v.respondedNs && v.respondedNs < resolution.confirmed.readNs && resolution.confirmed.readNs <= resolution.nowNs {true},
		]
		#Evaluate(_trustReview(r, resolution.confirmed, resolution.nowNs, len(resolution.receipts) == 1 && len(accepted) == 1))
	}
}
#ResolveTrust: #ResolveTrustFn & _resolveTrust
