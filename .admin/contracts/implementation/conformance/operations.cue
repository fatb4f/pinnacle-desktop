package plan

proposal: fragments: "operations": {
	"issue":      70
	"title":      "Constrain decoder effects independently of acceptance"
	"source":     ".admin/contracts/conformance/modules/operations.cue"
	"obligation": "Derive the expected reason and permitted effects for each isolated decoder case. Reserve emission after a valid input for a separate integrated test."
	"ci": {
		"profile": "offline"
		"checks": [
			"decoder-effects"
		]
	}
	"owns": [
		".admin/contracts/conformance/modules/operations.cue",
		"crates/signal-contract/src/lib.rs",
		"crates/signal-contract/src/decoder.rs",
		"crates/desktop-native/src/lib.rs",
		".admin/contracts/conformance/probe/Cargo.toml",
		".admin/contracts/conformance/probe/Cargo.lock",
		".admin/contracts/conformance/probe/src/main.rs",
	]
	"needs": [
		"semantics"
	]
	"reject": "Require a measured zero on both paths. A confirmed dispatch violates the contract even if decoding or detector evidence is missing."
}
