package desktop

import "example.org/desktop/src/cue/platform"

observed: close({
	for id in ["pinnacle", "otel", "rust", "python", "notifications", "systemd"] {
		(id): platform.#Observation
	}
})
assessment: {
	for id, item in observed {
		(id): {
			observation: item
			decision:    platform.Decide(item.state)
		}
	}
}
