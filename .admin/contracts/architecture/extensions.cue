@experiment(functions)

package architecture

// Alternatives for a future revision of the same desktop profile.
#Extensions: {
	steel: {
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
