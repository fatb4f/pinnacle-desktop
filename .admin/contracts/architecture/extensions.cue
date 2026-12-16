@experiment(functions)

package architecture

import "list"

// Alternatives for a future revision of the same desktop profile.
#Extensions: {
	steel: {
		interface: {
			inputs:     ["epoch", "eligible"]
			results:    ["action", "abstain"]
			meaning:    "Return exactly one eligible action ID or abstain. Rust checks the snapshot epoch and current eligibility again before dispatch."
			reloadRule: "Load and test a candidate separately, then swap atomically. Retain the last good policy on failure."
		}
		stage:             "deferred"
		trigger:           "stateful-policy-beyond-static-projections"
		preferred:         "rust-controller-worker"
		alternatives:      ["isolated-process", "python-development-vm"]
		deterministic:     "equal-to-reference"
		adaptive:          "member-of-admissible-set"
		fallback:          {abstain: true}
		authorization:     "rust-revalidate"
		directCompositor:  false
		criticalInputPath: false
		execution: {
			ownership:         "thread-affine"
			reentrant:         false
			hardLimitVerified: false
			onUnbounded:       "isolate-or-disable"
			invalidResult:     "no-mutation"
		}
		reload: {
			active:     {request: "loading"}
			loading:    {loaded: "validating", failure: "rollback"}
			validating: {valid: "testing", failure: "rollback"}
			testing:    {passed: "committing", failure: "rollback"}
			committing: {swapped: "active", failure: "rollback"}
			rollback:   {retainLastGood: "active"}
		}
	}
	conversion: {
		native:          ["IntoSteelVal", "FromSteelVal"]
		registration:    "RegisterFn"
		fallbackStudy:   "custom-serde-backend"
		when:            "Consider a custom Serde backend only if repeated nested record conversions justify the extra mapping rules."
		preserve:        ["symbol-vs-string", "list-vs-vector", "void-vs-null", "exact-vs-inexact"]
		integerOverflow: "reject-on-wire"
		nonfinite:       "reject"
		unknown:         "reject"
		cycles:          "reject"
		identity:        "copy-values"
		maxDepth:        64
		maxElements:     100000
		handles:         {scope: "vm-local", checkOwner: true, checkGeneration: true, dbus: false}
	}
	pyo3:    {stage: "deferred", trigger: "measured-need-for-in-process-python-rust"}
	maturin: {stage: "deferred", trigger: "wheel-distribution-of-extension-or-binary"}
}
_extensions: #Extensions

// Project the signature separately from the external Scheme implementation.
// The controller supplies the snapshot and checks membership after conversion.
#PolicyInput:  {epoch: uint64, eligible: [...#ActionID]}
#PolicyOutput: {action: #ActionID} | {abstain: true}
#PolicyFn:     func(snapshot: #PolicyInput) -> #PolicyOutput

// Membership is necessary but never sufficient for a compositor mutation.
_policyCheck: func(snapshot: #PolicyInput, result: #PolicyOutput, current: uint64) -> ("candidate" | "reject" | "abstain"): {
	if snapshot.epoch != current {"reject"}
	if snapshot.epoch == current {
		if result.abstain != _|_ {"abstain"}
		if result.action != _|_ {
			if list.Contains(snapshot.eligible, result.action) {"candidate"}
			if !list.Contains(snapshot.eligible, result.action) {"reject"}
		}
	}
}
