@experiment(functions)

package modules

// The model describes its own implementation using the same schema as clients.
#Architecture: #Module & {
	packageName: "template"
	modules: {
		"architecture.cue": [
			{name: "#Architecture", kind: "schema", doc: "Registry of this package and its public declarations."},
			{name: "contract", kind: "value", doc: "Concrete introspection data for adapters."},
		]
		"model.cue": [
			{name: "#Definition", kind: "schema", doc: "Public CUE definition label."},
			{name: "#Toolchain", kind: "schema", doc: "Shared CUE and Python toolchain baseline for contract packages."},
			{name: "#Export", kind: "schema", doc: "Documented schema, signature, function or value."},
			{name: "#Module", kind: "schema", doc: "A function package with unique names and resolved signatures."},
		]
		"build.cue": [
			{name: "#Contract", kind: "schema", doc: "Wire shape of a compiled module catalog."},
			{name: "#BuildFn", kind: "signature", doc: "Accept a module and return its catalog."},
			{name: "#Build", kind: "function", signature: "#BuildFn", doc: "Derive a sorted export list and ownership index."},
		]
		"evidence.cue": [
			{name: "#PromotionPolicy", kind: "schema", doc: "Required checks and their freshness limit."},
			{name: "#Binding", kind: "schema", doc: "Identity of one contract, artifact and run."},
			{name: "#SpanEvidence", kind: "schema", doc: "Normalized OTLP check observation."},
			{name: "#Review", kind: "schema", doc: "Independent target, measurements, clock and observations."},
		]
		"promotion.cue": [
			{name: "#Verdict", kind: "schema", doc: "Eligibility decision with policy and reasons."},
			{name: "#GateFn", kind: "signature", doc: "Evaluate one implementation against a function policy."},
			{name: "#Gate", kind: "function", signature: "#GateFn", doc: "Require fresh and complete OTLP evidence for this candidate."},
		]
		"resolve.cue": [
			{name: "#ResolveFn", kind: "signature", doc: "Look up a public declaration by name."},
			{name: "#Resolve", kind: "function", signature: "#ResolveFn", doc: "Return the declaration or fail on an unknown name."},
		]
	}
}

contract: #Build(spec: #Architecture)
