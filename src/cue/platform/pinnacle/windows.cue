package pinnacle

#Windows: {
	layout:             "master-stack"
	placement:          "manual"
	maximizeOnOpen:     "org.wezfurlong.wezterm"
	numberedNavigation: false
	showTagNames:       false
	outputs: {
		internal: =~"^[A-Za-z][A-Za-z0-9_.-]{0,62}$"
		external: =~"^[A-Za-z][A-Za-z0-9_.-]{0,62}$" & !=internal
		mode:     "preferred"
		scale:    1
		position: {
			internal: {x: 0, y: 0}
			external: {x: int32 & >0, y: 0}
		}
	}
	cycle: {
		order:      "layout"
		scope:      "same-output-active-tag"
		wrap:       true
		fullscreen: true
	}
	navigation: {
		order:         "first-eligible"
		activeTag:     true
		enabledOutput: true
		mapped:        true
		wrap:          false
	}
}
