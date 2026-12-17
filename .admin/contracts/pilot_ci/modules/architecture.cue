@experiment(functions)

package modules

import model "example.org/desktop/.admin/contracts/template"

#Architecture: model.#Module & {
	packageName: "pilot_ci"
	modules: {
		"toolchain.cue": [{name: "tools", kind: "value", doc: "Pinned tools and hosted base image."}]
		"fixture.cue":   [{name: "fixture", kind: "value", doc: "Reviewed public pilot graph identities and body digests."}]
		"architecture.cue": [
			{"name": "#Architecture", "kind": "schema", "doc": "Hosted pilot Architecture schema."}
			{"name": "contract", "kind": "value", "doc": "Hosted pilot contract value."}
		]
		"profiles.cue": [
			{"name": "#Check", "kind": "schema", "doc": "Hosted pilot Check schema."}
			{"name": "#Profile", "kind": "schema", "doc": "Hosted pilot Profile schema."}
			{"name": "profiles", "kind": "value", "doc": "Hosted pilot profiles value."}
			{"name": "#SelectFn", "kind": "signature", "doc": "Hosted pilot SelectFn signature."}
			{"name": "#Select", "kind": "function", "doc": "Resolve the fixed PR profile from trusted identity and approved base.", "signature": "#SelectFn"}
		]
		"evidence.cue": [
			{name: "#OID", kind: "schema", doc: "Nonzero Git object identifier."}
			{name: "#Digest", kind: "schema", doc: "Nonzero SHA-256 digest."}
			{name: "#Nanos", kind: "schema", doc: "Positive unsigned timestamp in Unix nanoseconds."}
			{"name": "#Request", "kind": "schema", "doc": "Hosted pilot Request schema."}
			{"name": "#Measured", "kind": "schema", "doc": "Hosted pilot Measured schema."}
			{"name": "#Binding", "kind": "schema", "doc": "Hosted pilot Binding schema."}
			{"name": "#Observation", "kind": "schema", "doc": "Hosted pilot Observation schema."}
			{"name": "#Trust", "kind": "schema", "doc": "Hosted pilot Trust schema."}
			{"name": "#Review", "kind": "schema", "doc": "Hosted pilot Review schema."}
			{"name": "#EvidenceResult", "kind": "schema", "doc": "Hosted pilot EvidenceResult schema."}
			{"name": "#Verdict", "kind": "schema", "doc": "Hosted pilot Verdict schema."}
			{"name": "#EvidenceCheckFn", "kind": "signature", "doc": "Hosted pilot EvidenceCheckFn signature."}
			{"name": "#EvidenceCheck", "kind": "function", "doc": "Check evidence consistency without claiming authenticated provenance.", "signature": "#EvidenceCheckFn"}
			{"name": "#EvaluateFn", "kind": "signature", "doc": "Hosted pilot EvaluateFn signature."}
			{"name": "#Evaluate", "kind": "function", "doc": "Require authenticated, fresh, complete hosted evidence while preserving pilot hold.", "signature": "#EvaluateFn"}
		]
		"trust_adapter.cue": [
			{name: "#TrustPolicy", kind: "schema", doc: "Independently commissioned principal fingerprints by role."}
			{name: "#TrustSnapshot", kind: "schema", doc: "Timed readback of platform identity and effective reviews."}
			{name: "#PlatformFacts", kind: "schema", doc: "Independent discovery, source and archive measurements."}
			{name: "#EffectiveReview", kind: "schema", doc: "Authenticated effective review after supersession and withdrawal checks."}
			{name: "#CandidateApproval", kind: "schema", doc: "Reviewed PR, head, base and tree."}
			{name: "#HarnessApproval", kind: "schema", doc: "Reviewed workflow path, revision and harness bytes."}
			{name: "#ObserverProof", kind: "schema", doc: "Authenticated observation subject and validity interval."}
			{name: "#IsolationCheck", kind: "schema", doc: "Measured sandbox state of a required check."}
			{name: "#IsolationProof", kind: "schema", doc: "Independent per-check runtime attestation."}
			{name: "#TrustRequest", kind: "schema", doc: "Independent inputs to hosted qualification."}
			{name: "#ReplayClaim", kind: "schema", doc: "All run and span keys for one transaction."}
			{name: "#TrustPlan", kind: "schema", doc: "Non-admitting verdict and zero or one atomic claim."}
			{name: "#ReplayReceipt", kind: "schema", doc: "Authenticated transaction response."}
			{name: "#TrustResolution", kind: "schema", doc: "Preflight request, final clock and live ledger response."}
			{name: "#PlanTrustFn", kind: "signature", doc: "PlanTrust signature."}
			{name: "#PlanTrust", kind: "function", signature: "#PlanTrustFn", doc: "Derive the five gates and plan one replay transaction."}
			{name: "#ResolveTrustFn", kind: "signature", doc: "ResolveTrust signature."}
			{name: "#ResolveTrust", kind: "function", signature: "#ResolveTrustFn", doc: "Recheck evidence at completion and require one durable atomic response."}
		]
	}
}

contract: model.#Build(spec: #Architecture)
