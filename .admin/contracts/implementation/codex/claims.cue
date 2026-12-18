package plan

proposal: fragments: "claims": {
	"issue":      64
	"title":      "Reconcile shared execution claims after interruption"
	"source":     ".admin/contracts/codex/modules/claims.cue"
	"obligation": "Specify one durable claim authority for competing clients and an idempotency boundary for each effect. Keep uncertain outcomes on hold until independently reconciled."
	"ci": {
		"profile": "offline"
		"checks": [
			"claim-recovery"
		]
	}
	"owns": [
		".admin/contracts/codex/modules/claims.cue"
	]
	"reject": "Independent local claim directories cannot establish cross-client exclusion. Require readback of the existing claim and result before recovery."
	"needs": [
		"handoff"
	]
}
