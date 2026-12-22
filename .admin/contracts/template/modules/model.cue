package modules

import "list"

#Definition: string & =~"^#[A-Z][A-Za-z0-9]*$"

// Shared toolchain baseline inherited by all contract packages and adapters.
#Toolchain: {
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

// Function and signature labels are definitions so JSON stays data-only.
#Export: {
	name: #Definition
	kind: "schema" | "signature"
	doc:  string & =~"\\S"
} | {
	name:       #Definition
	kind:       "function"
	signature:  #Definition
	promotion?: #PromotionPolicy
	doc:        string & =~"\\S"
} | {
	name: string & =~"^[a-z][A-Za-z0-9]*$"
	kind: "value"
	doc:  string & =~"\\S"
}

// A declaration describes one importable package, relative to its own root.
#Module: {
	apiVersion:      "host.function-module/v1"
	packageName:     string & =~"^[a-z][a-z0-9_]*$" & !="modules"
	language:        #Toolchain.cue.language
	toolchain:       #Toolchain
	experiment:      "functions"
	entrypoint:      "main.cue"
	moduleDirectory: "modules"
	modules: {
		"architecture.cue"!:                                                    [#Export, ...#Export]
		[=~"^[a-z][a-z0-9_]*\\.cue$" & !="main.cue" & !~"_(tool|test)\\.cue$"]: [#Export, ...#Export]
	}

	// Both roots belong to the registry fragment. Additional names are allowed.
	_registry: [true, true] & [
		for name in ["#Architecture", "contract"] {
			list.Contains([for e in modules["architecture.cue"] if e.kind == "schema" || e.kind == "value" {e.name}], name)
		}
	]
	let entries = [for _, group in modules for e in group {e}]
	let signatures = [for e in entries if e.kind == "signature" {e.name}]
	_unique: list.UniqueItems() & [for e in entries {e.name}]
	_functions: list.MinItems(1) & [for e in entries if e.kind == "function" {
		list.Contains(signatures, e.signature) & true
	}]
}
