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
	}
}

contract: model.#Build(spec: #Architecture)
