package pinnacle

#Focus: {
	source:        "keyboard"
	missingTarget: "stay"
	directional:   "same-output"
	monitor:       "nearest-enabled-in-direction"
	pointer: {
		follow:      "verified-output-focus"
		motion:      "preserve-local-position"
		unavailable: "focus-only"
		backend:     "tty"
		device:      {name: "keyd virtual pointer", vendor: 0x0fac, product: 0x1ade, acceleration: "flat"}
	}
	overview:  "visible-across-outputs"
	selection: "raise-and-focus"
	move:      "follow-verified-destination"
}
