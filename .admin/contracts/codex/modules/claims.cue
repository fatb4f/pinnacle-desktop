package modules

// Reserve (run, attempt) across clients before dispatch. The runId binds
// the winner's payload, never the uniqueness key. Preserve interrupted claims.
#Claim: {
	run!:         _run
	attempt!:     int & >0
	runId!:       _runID
	store!:       "shared-durable"
	reservation!: "atomic-before-dispatch"
	state!:       "started" | "completed" | "failed" | "uncertain"
	if attempt == 1 {previous!: "none"}
	if attempt > 1 {previous!: "reconciled" | "uncertain"}
}
