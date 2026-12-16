package architecture

import "strings"

// A historical test vector, never a second desired deployment.
#Layer: "default" | "navigate"
#Mod:   "required" | "forbidden" | "ignored"
#Mask: {
	super:            *"forbidden" | #Mod
	shift:            *"forbidden" | #Mod
	ctrl:             *"forbidden" | #Mod
	alt:              *"forbidden" | #Mod
	iso_level3_shift: *"forbidden" | #Mod
	iso_level5_shift: *"forbidden" | #Mod
}
#Bind: {
	layer:       #Layer
	group:       #Text
	description: #Text
	action:      #Text
	kind:        "key" | "mouse"
	code:        uint32 & >0
	mods:        #Mask
	edge:        *"press" | "release"
	locked:      false
}
#Capability: {
	kind:   "enter_layer"
	target: #Layer
} | {
	kind:      "focus_window" | "focus_output"
	direction: "left" | "right" | "up" | "down"
} | {
	kind:   "switch_tag" | "move_to_tag" | "spawn"
	target: #Text
} | {
	kind: "quit" | "reload" | "close_window" | "toggle_floating" | "toggle_maximized" |
		"toggle_fullscreen" | "move_window" | "resize_window"
}
#Owner: {
	owner:    "pinnacle"
	argv:     [#Text, ...#Text]
	lifetime: "interactive"
} | {
	owner:      "systemd"
	unit:       string & =~"^[a-zA-Z0-9_.-]+[.]service$"
	activation: "session"
}
#Preview: {
	status:   "provisional"
	activate: false
	layers:   {default: #Text, navigate: #Text}
	groups: [string]: #Text
	input: {xkb: #Text, rate: uint, delayMs: uint}
	processes: [string]: #Owner
	tags: [string]:      #Text
	layout:   "MasterStack"
	xwayland: true
	rules:    []
	packages: [string]: {role: #Text, required: bool}
	actions: [string]:  #Capability
	bindings: {[string]: #Bind, enter_nav!: #Bind, exit_nav!: #Bind}
	modal: {
		initial:                 "default"
		changesControllerHealth: false
		transitions: [for id, bind in bindings if actions[bind.action].kind == "enter_layer" {
			binding: id
			from:    bind.layer
			to:      actions[bind.action].target
		}]
	}
	// Fail closed on missing references, overlapping registrations or loss of
	// either recovery chord. Opposite edge callbacks can share a registration.
	let acts = actions
	let bs = bindings
	let procs = processes
	let tagSet = tags
	_links: {
		for id, b in bs {
			(id): {
				label:      b.group & or([for key, _ in groups {key}])
				capability: acts[b.action]
				if acts[b.action].kind == "spawn" {owner: "pinnacle" & procs[acts[b.action].target].owner}
				if acts[b.action].kind == "switch_tag" || acts[b.action].kind == "move_to_tag" {tag: tagSet[acts[b.action].target]}
				if acts[b.action].kind == "quit" || acts[b.action].kind == "reload" {
					native: b.kind & "key"
					edge:   b.edge & "press"
				}
			}
		}
	}
	if len(bs) > 0 {
		_layers: {
			for layer, _ in layers {
				(layer): {
					for recovery in ["quit", "reload"] {
						(recovery): true & (len([for _, b in bs if b.layer == layer && acts[b.action].kind == recovery {b}]) == 1)
					}
				}
			}
		}
		_entry: true & (len([for t in modal.transitions if t.from == "default" && t.to == "navigate" {t}]) == 1)
		_exit:  true & (len([for t in modal.transitions if t.from == "navigate" && t.to == "default" {t}]) == 1)
	}
	_collisions: [for i, a in bs for j, b in bs if i < j &&
		a.layer == b.layer && a.kind == b.kind && a.code == b.code &&
		len([for k, v in a.mods if v != "ignored" && b.mods[k] != "ignored" && v != b.mods[k] {k}]) == 0 {
		"\(i)/\(j)"
	}] & []
	_wire: {for row in _rows {
		(row.id): acts[row.id] & {kind: "focus_window", direction: strings.ToLower(row.direction)}
	}}
}

// Normalized from generated/preview/runtime.json in the pinned audit bundle.
_preview: #Preview & {
	layers: {
		"default":  "Desktop"
		"navigate": "Directional navigation"
	}
	groups: {
		"navigation": "Navigation"
		"process":    "Applications"
		"session":    "Session"
		"tag":        "Tags"
		"window":     "Window"
	}
	input: {
		"xkb":     "us"
		"rate":    30
		"delayMs": 400
	}
	packages: {
		"alacritty":              {"role": "terminal", "required": true}
		"gnome-keyring":          {"role": "secret", "required": false}
		"mako":                   {"role": "notifications", "required": true}
		"polkit-gnome":           {"role": "polkit", "required": true}
		"swaylock":               {"role": "lock", "required": true}
		"waybar":                 {"role": "panel", "required": true}
		"xdg-desktop-portal-gtk": {"role": "portal", "required": true}
		"xdg-desktop-portal-wlr": {"role": "portal", "required": true}
	}
	processes: {
		"notifications": {"activation": "session", "owner": "systemd", "unit": "host-notifications.service"}
		"panel":         {"activation": "session", "owner": "systemd", "unit": "host-panel.service"}
		"terminal":      {"argv": ["alacritty"], "lifetime": "interactive", "owner": "pinnacle"}
	}
	tags: {
		"four":  "4"
		"one":   "1"
		"three": "3"
		"two":   "2"
	}
	actions: {
		"close":        {"kind": "close_window"}
		"enter_nav":    {"kind": "enter_layer", "target": "navigate"}
		"exit_nav":     {"kind": "enter_layer", "target": "default"}
		"floating":     {"kind": "toggle_floating"}
		"focus_down":   {"direction": "down", "kind": "focus_window"}
		"focus_left":   {"direction": "left", "kind": "focus_window"}
		"focus_right":  {"direction": "right", "kind": "focus_window"}
		"focus_up":     {"direction": "up", "kind": "focus_window"}
		"fullscreen":   {"kind": "toggle_fullscreen"}
		"maximized":    {"kind": "toggle_maximized"}
		"move":         {"kind": "move_window"}
		"move_four":    {"kind": "move_to_tag", "target": "four"}
		"move_one":     {"kind": "move_to_tag", "target": "one"}
		"move_three":   {"kind": "move_to_tag", "target": "three"}
		"move_two":     {"kind": "move_to_tag", "target": "two"}
		"output_down":  {"direction": "down", "kind": "focus_output"}
		"output_left":  {"direction": "left", "kind": "focus_output"}
		"output_right": {"direction": "right", "kind": "focus_output"}
		"output_up":    {"direction": "up", "kind": "focus_output"}
		"quit":         {"kind": "quit"}
		"reload":       {"kind": "reload"}
		"resize":       {"kind": "resize_window"}
		"switch_four":  {"kind": "switch_tag", "target": "four"}
		"switch_one":   {"kind": "switch_tag", "target": "one"}
		"switch_three": {"kind": "switch_tag", "target": "three"}
		"switch_two":   {"kind": "switch_tag", "target": "two"}
		"terminal":     {"kind": "spawn", "target": "terminal"}
	}
	bindings: {
		"close":           {"layer": "default", "group": "window", "description": "Close focused window", "action": "close", "code": 99, "kind": "key", "mods": {"shift": "required", "super": "required"}}
		"enter_nav":       {"layer": "default", "group": "navigation", "description": "Enter navigation mode", "action": "enter_nav", "code": 110, "kind": "key", "mods": {"super": "required"}}
		"exit_nav":        {"layer": "navigate", "group": "navigation", "description": "Return to default mode", "action": "exit_nav", "code": 65307, "kind": "key", "mods": {}}
		"floating":        {"layer": "default", "group": "window", "description": "Toggle floating", "action": "floating", "code": 32, "kind": "key", "mods": {"ctrl": "required", "super": "required"}}
		"focus_down":      {"layer": "navigate", "group": "navigation", "description": "Focus closest window down", "action": "focus_down", "code": 106, "kind": "key", "mods": {}}
		"focus_left":      {"layer": "navigate", "group": "navigation", "description": "Focus closest window left", "action": "focus_left", "code": 104, "kind": "key", "mods": {}}
		"focus_right":     {"layer": "navigate", "group": "navigation", "description": "Focus closest window right", "action": "focus_right", "code": 108, "kind": "key", "mods": {}}
		"focus_up":        {"layer": "navigate", "group": "navigation", "description": "Focus closest window up", "action": "focus_up", "code": 107, "kind": "key", "mods": {}}
		"fullscreen":      {"layer": "default", "group": "window", "description": "Toggle fullscreen", "action": "fullscreen", "code": 102, "kind": "key", "mods": {"super": "required"}}
		"maximized":       {"layer": "default", "group": "window", "description": "Toggle maximized", "action": "maximized", "code": 109, "kind": "key", "mods": {"super": "required"}}
		"move":            {"layer": "default", "group": "window", "description": "Interactive move", "action": "move", "code": 272, "kind": "mouse", "mods": {"super": "required"}}
		"move_four":       {"layer": "default", "group": "tag", "description": "Move window to tag 4", "action": "move_four", "code": 52, "kind": "key", "mods": {"shift": "required", "super": "required"}}
		"move_one":        {"layer": "default", "group": "tag", "description": "Move window to tag 1", "action": "move_one", "code": 49, "kind": "key", "mods": {"shift": "required", "super": "required"}}
		"move_three":      {"layer": "default", "group": "tag", "description": "Move window to tag 3", "action": "move_three", "code": 51, "kind": "key", "mods": {"shift": "required", "super": "required"}}
		"move_two":        {"layer": "default", "group": "tag", "description": "Move window to tag 2", "action": "move_two", "code": 50, "kind": "key", "mods": {"shift": "required", "super": "required"}}
		"output_down":     {"layer": "navigate", "group": "navigation", "description": "Focus output down", "action": "output_down", "code": 106, "kind": "key", "mods": {"shift": "required"}}
		"output_left":     {"layer": "navigate", "group": "navigation", "description": "Focus output left", "action": "output_left", "code": 104, "kind": "key", "mods": {"shift": "required"}}
		"output_right":    {"layer": "navigate", "group": "navigation", "description": "Focus output right", "action": "output_right", "code": 108, "kind": "key", "mods": {"shift": "required"}}
		"output_up":       {"layer": "navigate", "group": "navigation", "description": "Focus output up", "action": "output_up", "code": 107, "kind": "key", "mods": {"shift": "required"}}
		"quit_default":    {"layer": "default", "group": "session", "description": "Quit compositor (native)", "action": "quit", "code": 113, "kind": "key", "mods": {"ctrl": "required", "shift": "required", "super": "required"}}
		"quit_navigate":   {"layer": "navigate", "group": "session", "description": "Quit compositor (native)", "action": "quit", "code": 113, "kind": "key", "mods": {"ctrl": "required", "shift": "required", "super": "required"}}
		"reload_default":  {"layer": "default", "group": "session", "description": "Reload configuration (native)", "action": "reload", "code": 114, "kind": "key", "mods": {"ctrl": "required", "super": "required"}}
		"reload_navigate": {"layer": "navigate", "group": "session", "description": "Reload configuration (native)", "action": "reload", "code": 114, "kind": "key", "mods": {"ctrl": "required", "super": "required"}}
		"resize":          {"layer": "default", "group": "window", "description": "Interactive resize", "action": "resize", "code": 273, "kind": "mouse", "mods": {"super": "required"}}
		"switch_four":     {"layer": "default", "group": "tag", "description": "Switch to tag 4", "action": "switch_four", "code": 52, "kind": "key", "mods": {"super": "required"}}
		"switch_one":      {"layer": "default", "group": "tag", "description": "Switch to tag 1", "action": "switch_one", "code": 49, "kind": "key", "mods": {"super": "required"}}
		"switch_three":    {"layer": "default", "group": "tag", "description": "Switch to tag 3", "action": "switch_three", "code": 51, "kind": "key", "mods": {"super": "required"}}
		"switch_two":      {"layer": "default", "group": "tag", "description": "Switch to tag 2", "action": "switch_two", "code": 50, "kind": "key", "mods": {"super": "required"}}
		"terminal":        {"layer": "default", "group": "process", "description": "Open terminal", "action": "terminal", "code": 65293, "kind": "key", "mods": {"super": "required"}}
	}
}
