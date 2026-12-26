package pinnacle

import "list"

#Contract: {
	binds:     _
	input:     _
	processes: _
	session:   _
	actions:   _
	let keys = binds.keys
	let global = input.globalBuiltins
	let layers = binds.layers
	_uniqueLayers: true & list.UniqueItems(layers)
	_uniqueChords: true & list.UniqueItems([for b in keys {[b.layer, b.mods, b.key]}])
	_uniqueUnits:  true & list.UniqueItems([for _, p in processes if p.owner == "systemd" {p.unit}])
	_capabilities: [for k, _ in session.capabilities {k}]
	_serviceNames: [for s in _services {s.service}]
	_providers: [for cap, provider in session.capabilities {
		if !list.Contains(_serviceNames, provider) && provider != "external" {
			owner: "pinnacle" & processes[provider].owner
		}
		if provider == "external" {
			hasAction: >=1 & len([for _, a in actions if a.capability == cap {1}])
		}
	}]
	_actions: {
		for id, a in actions {
			(id): {
				group:      true & list.Contains(binds.groups, a.group)
				capability: true & list.Contains(_capabilities, a.capability)
			}
		}
	}
	_bindings: [for b in keys {
		knownLayer: true & list.Contains(layers, b.layer)
		if b.action == "EnterLayer" {knownTarget: true & list.Contains(layers, b.target)}
		if list.Contains(global, b.action) {
			onDefault: true & (b.layer == "default")
			exclusive: 1 & len([for other in keys if other.mods == b.mods && other.key == b.key {1}])
		}
	}]
	// A star graph deliberately bounds the stack. Every modal has an entry
	// from default and an unmodified Escape that clears the entire stack.
	_reachable: [for name in layers if name != "default" {
		entry: >=1 & len([for b in keys if b.action == "EnterLayer" if b.target == name {1}])
		exit:  1 & len([for b in keys if b.layer == name && b.action == "ExitLayer" {1}])
	}]
	_essential: [for id in ["Terminal", "Maximize", "Fullscreen", "Quit", "Reload"] {
		1 & len([for b in keys if b.layer == "default" && b.action == id {1}])
	}]
}
