package modules

import desktop "example.org/desktop/src/cue:desktop"

// Share the application's value constraints. Embedding its regular fields
// would let unification supply a missing kind before checking presence.
_focusKind: desktop.#Event.kind & "window.focused"
_windowID:  desktop.#Event.window_id
#Event:     {kind!: _focusKind, window_id!: _windowID}

_digest: string & =~"^sha256:[a-f0-9]{64}$" & !~"^sha256:0+$"
_git:    string & =~"^[a-f0-9]{40}$" & !~"^0+$"

// Linux amd64 execution pins for the isolated native review. The shared
// module continues to accept the stable compiler used by the CI projector.
_nativeTools: {
	python: "3.15.3"
	cue: {
		language: "v0.19.0"
		revision: "c6a22c6c282d3cb4d11e66acca4e23818f680a9b"
		archive:  "sha256:913a9aa6765b81a2193bf1ee9c481b40b0cdb40b8bba281f2a0388efc3aabc12"
		binary:   "sha256:cd543f555cee1628ecf59649050d506e8653dda73b34fb898e2da55faa298d1e"
	}
	collector: {
		version: "0.153.0"
		binary:  "sha256:94ba79a176cb816ea19683f6d30452e6ab805bfb87fa28e52ba320f26ef7e1d4"
	}
}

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
