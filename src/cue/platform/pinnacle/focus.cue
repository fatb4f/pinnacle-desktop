package pinnacle

#Focus: {
	source:        "keyboard"
	missingTarget: "stay"
	directional:   "same-output"
	monitor:       "explicit-output"
	pointer: {
		follow:      "verified-output-focus"
		motion:      "preserve-local-position"
		unavailable: "focus-only"
		backend:     "tty"
		device: {
			name:         "keyd virtual pointer"
			vendor:       0x0fac
			product:      0x1ade
			acceleration: "flat"
			accelSpeed:   0.0
		}
	}
	overview:  "visible-across-outputs"
	selection: "raise-and-focus"
	move:      "follow-verified-destination"
}
