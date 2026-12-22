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
		revision: "8617a06d5b458f502f741ea9a7d8afd1f91e7a3e"
		archive:  "sha256:d81cf3f28c5705db0e32534bfbc2a3203879556c71465646c8e8bbe34fcfd912"
		binary:   "sha256:714ba4ac4440783543938eb69d7f1bc0b14d2a2c190f8f9f72400cc5351e9526"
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
