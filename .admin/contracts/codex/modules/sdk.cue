package modules

#SDK: {
	dependency!:        "openai-codex==0.178.0"
	lockedEnvironment!: true
	thread!:            "fresh-ephemeral"
	checkout!:          "locked-test"
	sandbox!:           "read-only"
	approval!:          "never"
	writeConnectors!:   false
	fallback!:          false
	completed!:         bool
}
