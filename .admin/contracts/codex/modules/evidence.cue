@experiment(functions)

package modules

import (
	"encoding/json"
	"list"
	model "example.org/desktop/.admin/contracts/template"
)

#Cycle: {
	plan!:     #Handoff
	readback!: #Handoff
	activeProfile!: {
		worker!: string
		digest!: _digest
	}
	checkout!:     {clean!: true, locked!: true, ancestryVerified!: true, recoveryVerified!: true}
	claim!:        #Claim
	plugin!:       #Plugin
	sdk!:          #SDK
	nowNs!:        int & >0
	observations!: [...#Observation]
}

#Verdict: {
	reasons: [...string]
	if len(reasons) == 0 {offline: "eligible"}
	if len(reasons) != 0 {offline: "hold"}
	promotion:  "hold"
	authorized: false
}

#EvaluateFn: func(c: #Cycle) -> #Verdict

_evaluate: func(c: #Cycle) -> #Verdict: {
	// Materialize all required inputs even when only the decision is selected.
	if json.Validate(json.Marshal(c), #Cycle) {
		let p = c.plan
		let t = #Target(p)
		let gate = model.#Gate(spec: #Architecture, review: {
			target:   t
			measured: {contractDigest: c.readback.contractDigest, artifactDigest: c.plugin.installedDigest}
			nowNs:    c.nowNs
			spans:    [for o in c.observations {o.span}]
		})
		let rows = [for i, s in stages for o in c.observations if list.Contains(s.checks, o.span.check) {
			index: i
			owner: s.role
			obs:   o
		}]
		reasons: list.Concat([gate.reasons, [
			if p != c.readback {"handoff-drift"},
			if c.activeProfile.worker != p.route.worker || c.activeProfile.digest != p.profileDigest {"profile-drift"},
			if c.claim.run != p.run || c.claim.attempt != p.attempt || c.claim.runId != t.runId {"claim-mismatch"},
			if c.claim.state != "completed" || c.claim.previous == "uncertain" {"unresolved-claim"},
			if !c.sdk.completed {"incomplete-sdk"},
			for r in rows if r.obs.role != r.owner || r.obs.route != p.route {"wrong-attribution:\(r.obs.span.check)"},
			for i, a in rows for j, b in rows if i < j
			if (a.index == b.index) != (a.obs.actorDigest == b.obs.actorDigest) {"actor-conflict"},
			for a in rows for b in rows if a.index < b.index
			if a.obs.span.endNs >= b.obs.span.startNs {"out-of-order"},
		]])
	}
}

#Evaluate: #EvaluateFn & _evaluate
