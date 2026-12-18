package modules

import desktop "example.org/desktop/src/cue:desktop"

// Share the application's value constraints. Embedding its regular fields
// would let unification supply a missing kind before checking presence.
_focusKind: desktop.#Event.kind & "window.focused"
_windowID:  desktop.#Event.window_id
#Event:     {kind!: _focusKind, window_id!: _windowID}

_digest: string & =~"^sha256:[a-f0-9]{64}$" & !~"^sha256:0+$"
_git:    string & =~"^[a-f0-9]{40}$" & !~"^0+$"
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
