package plan

proposal: fragments: "compatibility": {
	"issue":      68
	"title":      "Bind the focus event to the reviewed API and codec"
	"source":     ".admin/contracts/conformance/modules/compatibility.cue"
	"obligation": "Constrain the real application event. Distinguish internal JSON, canonical ProtoJSON, the protobuf stream and D-Bus. Record candidate, source, descriptor, binary, contract, toolchain, dependency closure and attempt."
	"ci": {
		"profile": "offline"
		"checks": [
			"codec-boundaries"
		]
	}
	"owns": [
		".admin/contracts/conformance/modules/compatibility.cue",
		".admin/contracts/conformance/modules/architecture.cue",
		".admin/contracts/conformance/README.md",
	]
	"needs":  []
	"reject": "Reject the wrong field spelling and out-of-range application inputs. Require matched client and compositor provenance before a native compatibility claim."
}
