package swarm

#Role: "implementer" | "verifier" | "reviewer" | "integrator"

#SwarmProfile: {
	apiVersion: "agy.swarm/v1"
	repository: "pinnacle-desktop"
	toolchain: {
		cue: {
			track:    "release"
			language: "v0.18.0"
		}
		python: {
			track:        "host-local"
			version:      "3.14.10"
			ciStandalone: "3.15.3"
		}
	}
	authority: {
		contractRoot:   ".admin/contracts"
		architecture:   ".admin/contracts/architecture"
		ci:             ".admin/contracts/ci"
		codex:          ".admin/contracts/codex"
		conformance:    ".admin/contracts/conformance"
		implementation: ".admin/contracts/implementation"
		integration:    ".admin/contracts/integration"
		template:       ".admin/contracts/template"
		testing:        ".admin/contracts/testing"
		tree:           ".admin/contracts/tree"
		worktrees:      ".admin/contracts/worktrees"
	}
	execution: {
		worktreePolicy:                  "locked-named-per-topic"
		testCheckoutPrefix:              "pinnacle-test/"
		commitInTestTree:                false
		automaticDeletion:               false
		automaticMerge:                  false
		automaticDeployment:             false
		promotionDefault:                "hold"
		maxConcurrentWritersPerWorktree: 1
	}
	roles: {
		implementer: {
			sandbox: "workspace-write"
			owns:    ["contracts-first", "adapter-projection", "crate-implementation"]
			forbid:  ["direct-main-push", "worktree-delete", "self-approval"]
		}
		verifier: {
			sandbox:                  "read-only"
			checks:                   ["cue-vet", "projection-consistency", "ownership", "offline-cache-replay", "decoder-effects"]
			requireFreshOTelEvidence: true
		}
		reviewer: {
			sandbox:               "read-only"
			independentFrom:       ["implementer"]
			requireSeverityReport: true
		}
		integrator: {
			sandbox:           "workspace-write"
			fragmentMergeMode: "merge-preserve-ancestry"
			finalMainMode:     "squash-with-separate-approval"
		}
	}
	privacy: {
		forbidInGit: ["private-bindings", "local-paths", "raw-telemetry", "credentials", "thread-content"]
	}
}

profile: #SwarmProfile
