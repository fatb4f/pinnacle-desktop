package pinnacle

#Input: {
	dedicated:          "super"
	nested:             "alt"
	match:              "exact"
	edge:               "press"
	allowWhenLocked:    false
	allowWhenInhibited: false
	// The upstream dispatcher treats these specially before matching layers.
	globalBuiltins: ["Reload", "Quit"]
}

// Canonical, unshifted XKB symbols. No ignored modifiers, raw codes or
// aliases. Each admitted physical chord has just one representation.
#LayerName: =~"^[a-z][a-z0-9_-]{0,15}$"
#Hardware:  "XF86MonBrightnessUp" | "XF86MonBrightnessDown" | "XF86AudioRaiseVolume" | "XF86AudioLowerVolume" | "XF86AudioMute"
#Keyboard:  =~"^[a-z0-9]$" | "Escape" | "space" | "Return" | "Tab" | "Left" | "Right" | "Up" | "Down"
#Binding: {
	layer:  #LayerName
	mods:   "mod" | "mod+shift" | "mod+ctrl" | "shift" | "none"
	action: or([for name, _ in #Actions {name}])
	if action == "MoveGrab" {key: "btn_left"}
	if action == "ResizeGrab" {key: "btn_right"}
	if #Actions[action].capability == "osd" {key: #Hardware, mods: "none"}
	if action != "MoveGrab" && action != "ResizeGrab" && #Actions[action].capability != "osd" {key: #Keyboard}
	if layer == "default" && #Actions[action].capability != "osd" {mods: !="none" & !="shift"}
	if action == "EnterLayer" {
		layer:  "default"
		target: #LayerName & !="default"
	}
	if action == "ExitLayer" {
		layer: !="default"
		key:   "Escape"
		mods:  "none"
	}
}
