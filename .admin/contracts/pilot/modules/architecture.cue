@experiment(functions)

package modules

import model "example.org/desktop/.admin/contracts/template"

#Architecture: model.#Module & {
	packageName: "pilot"
	modules: {
		"architecture.cue": [
			{name: "#Architecture", kind: "schema", doc: "Pilot function registry."},
			{name: "contract", kind: "value", doc: "Compiled pilot catalog."},
		]
		"schema.cue": [
			{name: "#Edge", kind: "schema", doc: "Edge wire contract."},
			{name: "#Issue", kind: "schema", doc: "Issue wire contract."},
			{name: "#Label", kind: "schema", doc: "Label wire contract."},
			{name: "#Milestone", kind: "schema", doc: "Milestone wire contract."},
			{name: "#Identity", kind: "schema", doc: "Identity wire contract."},
			{name: "#Snapshot", kind: "schema", doc: "Snapshot wire contract."},
			{name: "#Message", kind: "schema", doc: "Message wire contract."},
			{name: "#Provenance", kind: "schema", doc: "Provenance wire contract."},
			{name: "#Page", kind: "schema", doc: "Ordered message identifiers and pagination cursor receipt."},
			{name: "#Grant", kind: "schema", doc: "Operator-approved additions for one pinned source."},
			{name: "#Request", kind: "schema", doc: "Request wire contract."},
			{name: "#Plan", kind: "schema", doc: "Plan wire contract."},
			{name: "edges", kind: "value", doc: "Ordered set of seven permitted additions."},
			{name: "pins", kind: "value", doc: "Reviewed native identities and body digests."},
			{name: "ports", kind: "value", doc: "Effect boundaries for Python adapters."},
			{name: "#ValidateDiscoveryFn", kind: "signature", doc: "Signature of ValidateDiscovery."},
			{name: "#ValidateDiscovery", kind: "function", doc: "Require successful complete observations.", signature: "#ValidateDiscoveryFn"},
			{name: "#ValidateIdentityFn", kind: "signature", doc: "Signature of ValidateIdentity."},
			{name: "#ValidateIdentity", kind: "function", doc: "Compare immutable registry and provenance.", signature: "#ValidateIdentityFn"},
			{name: "#ValidateGraphFn", kind: "signature", doc: "Signature of ValidateGraph."},
			{name: "#ValidateGraph", kind: "function", doc: "Reject contradictory, duplicate or unowned relationships.", signature: "#ValidateGraphFn"},
		]
		"adapter.cue": [
			{name: "#ValidateAuthorizationFn", kind: "signature", doc: "Signature of ValidateAuthorization."},
			{name: "#ValidateAuthorization", kind: "function", signature: "#ValidateAuthorizationFn", doc: "Require one separate, source-bound approval covering all missing links before repair."},
			{name: "#ClassifyDriftFn", kind: "signature", doc: "Signature of ClassifyDrift."},
			{name: "#ClassifyDrift", kind: "function", doc: "Separate ambiguous, converged and repairable states.", signature: "#ClassifyDriftFn"},
			{name: "#PlanReconciliationFn", kind: "signature", doc: "Signature of PlanReconciliation."},
			{name: "#PlanReconciliation", kind: "function", doc: "Derive the ordered subset of permitted additions.", signature: "#PlanReconciliationFn"},
			{name: "#CheckPreconditionsFn", kind: "signature", doc: "Signature of CheckPreconditions."},
			{name: "#CheckPreconditions", kind: "function", doc: "Rebind the proposed plan to a fresh unchanged request.", signature: "#CheckPreconditionsFn"},
			{name: "#CheckProgressFn", kind: "signature", doc: "Signature of CheckProgress."},
			{name: "#CheckProgress", kind: "function", doc: "Accept exactly one observed addition before resuming.", signature: "#CheckProgressFn"},
		]
		"verification.cue": [
			{name: "#Deterministic", kind: "schema", doc: "Counts from exhaustive and directed regression campaigns."},
			{name: "#Generated", kind: "schema", doc: "Hypothesis machine starts and rule counts."},
			{name: "#Coverage", kind: "schema", doc: "Measured campaign results and deterministic end time."},
			{name: "#MeasureChecksFn", kind: "signature", doc: "Signature of MeasureChecks."},
			{name: "#MeasureChecks", kind: "function", signature: "#MeasureChecksFn", doc: "Derive check results independently of the observer's span status."},
			{name: "#VerifyConvergenceFn", kind: "signature", doc: "Signature of VerifyConvergence."},
			{name: "#VerifyConvergence", kind: "function", doc: "Verify the complete topology independently of planning.", signature: "#VerifyConvergenceFn"},
			{name: "#EvaluateQualificationFn", kind: "signature", doc: "Signature of EvaluateQualification."},
			{name: "#EvaluateQualification", kind: "function", doc: "Evaluate revision-bound provisional evidence.", signature: "#EvaluateQualificationFn", promotion: {maxAgeSeconds: 3600, checks: ["discovery-completeness", "identity-integrity", "graph-integrity", "conflict-zero-write", "missing-link-recovery", "lost-response-recovery", "concurrent-drift", "conversation-integrity", "independent-verification", "idempotent-replay"]}},
		]
	}
}

contract: model.#Build(spec: #Architecture)
