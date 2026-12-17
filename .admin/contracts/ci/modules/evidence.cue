@experiment(functions)

package modules

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	model "example.org/desktop/.admin/contracts/template"
)

_oid:    string & =~"^[0-9a-f]{40}$" & !~"^0+$"
_digest: string & =~"^sha256:[0-9a-f]{64}$" & !~"^sha256:0+$"
#Invocation: {
	request!:         #Request
	head!:            _oid
	base!:            _oid
	tree!:            _oid
	contractDigest!:  _digest
	artifactDigest!:  _digest
	toolchainDigest!: _digest
	run!:             int & >0
	attempt!:         int & >0
}
#Observation: {
	measured!: {
		contractDigest!: _digest
		artifactDigest!: _digest
	}
	spans!: [...model.#SpanEvidence]
}

#BindFn: func(invocation: #Invocation) -> model.#Binding
_bind: func(invocation: #Invocation) -> model.#Binding: model.#Binding & {
	let p = #CIProfile(invocation.request)
	packageName:    "ci"
	symbol:         "#Evaluate"
	contractDigest: invocation.contractDigest
	artifactDigest: invocation.artifactDigest
	// A fixed-order array and sorted checks make key order immaterial.
	runId: hex.Encode(sha256.Sum256(json.Marshal([
		"pinnacle.ci/v1", p.topic, p.unit, p.profile, p.checks, p.maxAgeSeconds,
		invocation.head, invocation.base, invocation.tree,
		invocation.contractDigest, invocation.artifactDigest, invocation.toolchainDigest,
		invocation.run, invocation.attempt,
	])))
}
#Bind: #BindFn & _bind
