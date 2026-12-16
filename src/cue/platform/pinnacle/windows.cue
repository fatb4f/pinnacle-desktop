package pinnacle

#Windows: {
	layout:             "master-stack"
	placement:          "manual"
	numberedNavigation: false
	showTagNames:       false
	outputs: {
		internal: =~"^[A-Za-z][A-Za-z0-9_.-]{0,62}$"
		external: =~"^[A-Za-z][A-Za-z0-9_.-]{0,62}$" & !=internal
	}
	navigation: {
		order:         "first-eligible"
		activeTag:     true
		enabledOutput: true
		mapped:        true
		wrap:          false
	}
}
