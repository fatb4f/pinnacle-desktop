@experiment(functions)

package modules

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	model "example.org/desktop/.admin/contracts/template"
)

_digest: string & =~"^sha256:[a-f0-9]{64}$"
_oid:    string & =~"^[a-f0-9]{40}$" & !~"^0+$"
_run:    string & =~"^[A-Za-z0-9_-]{1,96}$"
_runID:  string & =~"^[a-f0-9]{64}$"

#Handoff: {
	run!:                _run
	attempt!:            int & >0
	route!:              #Route
	base!:               _oid
	head!:               _oid & !=base
	tree!:               _oid
	recovery!:           {ref!: string & =~"^refs/heads/recovery/[a-z0-9][a-z0-9_-]*$", commit!: head}
	workerRevision!:     _oid
	profileDigest!:      _digest
	prerequisiteDigest!: _digest
	adapterDigest!:      "sha256:d632d59ae784894d45b2d0f2bfef4514e267a7bebf80304bd2bc02173fffb759" | "sha256:aef6a58348a82d6170b3005a749b6c4ff082471e9cb0e200c5de22fa22348ac9"
	if attempt == 1 {previousResult!: "none"}
	if attempt > 1 {previousResult!: _digest}
	toolchain!:      _digest
	contractDigest!: _digest
	artifactDigest!: _digest
}

#TargetFn: func(h: #Handoff) -> model.#Binding

// An ordered JSON array makes the digest independent of input key ordering.
_target: func(h: #Handoff) -> model.#Binding: {
	packageName:    "codex"
	symbol:         "#Evaluate"
	contractDigest: h.contractDigest
	artifactDigest: h.artifactDigest
	runId: hex.Encode(sha256.Sum256(json.Marshal([
		h.run, h.attempt, h.route.client, h.route.controller, h.route.worker,
		h.base, h.head, h.tree, h.recovery.ref, h.recovery.commit,
		h.workerRevision, h.adapterDigest, h.toolchain, h.contractDigest, h.artifactDigest, h.previousResult,
		h.profileDigest, h.prerequisiteDigest,
	])))
}

#Target: #TargetFn & _target
