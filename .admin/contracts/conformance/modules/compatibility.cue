package modules

import desktop "example.org/desktop/src/cue:desktop"

// Use the application schema for admissible input. Keep the out-of-domain
// probe as encoded JSON until it crosses the decoder under test.
#Event: desktop.#Event & {kind: "window.focused"}

_digest: string & =~"^sha256:[a-f0-9]{64}$"
_git:    string & =~"^[a-f0-9]{40}$"
#Binding: {
	head!:       _git
	base!:       _git
	tree!:       _git
	source!:     _git
	descriptor!: _digest
	contract!:   _digest
	artifact!:   _digest
	toolchain!:  _digest
	closure!:    _digest
	codec!:      "serde-json" | "protojson" | "protobuf" | "dbus"
	run!:        string & =~"^[a-zA-Z0-9_-]+$"
	attempt!:    int & >0
}

boundaries: {
	"serde-json": {field: "window_id", implementation: "serde_json", shape: "internal Event"}
	protojson:    {field: "windowId", implementation: "pbjson", shape: "canonical protobuf JSON"}
	protobuf:     {field: 1, implementation: "prost/tonic", shape: "WindowFocusedResponse uint32"}
	dbus:         {implementation: "zbus/zvariant", shape: "separately allowlisted operation"}
}
