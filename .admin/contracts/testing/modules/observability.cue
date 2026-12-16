@experiment(functions)

package modules

// Record only bounded outcomes. The capture uses the same logical window
// for each run. No terminal text, screenshots or real identifiers escape.
#Presentation: {
	markerInBuffer!: bool
	frame!:          "updated" | "stalled" | "unavailable"
	events!:         [...or(_signals.names)]
}

_signals: {
	source:      "src/cue/policy.cue"
	projections: ["generated/events.py", "generated/events.rs"]
	names:       ["window.created", "window.focused", "window.destroyed"]
	attribute:   {key: "window.id", type: "int64", min: 0, max: 4294967295}
	retain:      false
}

#CompareFn: func(control: #Presentation, injected: #Presentation) -> string
_compare: func(control: #Presentation, injected: #Presentation) -> string: {
	let valid = control.markerInBuffer && injected.markerInBuffer && control.frame == "updated" && injected.frame == "stalled"
	if !valid || len(control.events) == 0 || len(injected.events) == 0 {"inconclusive"}
	if valid && len(control.events) > 0 && len(injected.events) > 0 {
		if control.events == injected.events {"blind-spot"}
		if control.events != injected.events {"different-events"}
	}
}
#Compare: #CompareFn & _compare

_example: {
	control:  #Presentation & {markerInBuffer: true, frame: "updated", events: _signals.names}
	injected: #Presentation & {markerInBuffer: true, frame: "stalled", events: _signals.names}
	verdict:  "blind-spot" & #Compare(control, injected)
}
_fixture: {
	application: "WezTerm"
	status:      "synthetic"
	method:      "In a disposable nested session write a synthetic marker. Check the pane buffer with wezterm cli get-text and independently observe whether the marker reaches a presented frame within the test budget."
	comparison:  "Compare the event sequences for the same logical window. An unavailable probe or unconfirmed injection is inconclusive. Different events alone do not establish causality."
	minimum:     "The harness needs a bounded frame outcome correlated with the marker and its deadline. Export only the outcome. Discard marker text, frames, raw IDs and timestamps."
	limit:       "This constructed pair demonstrates an instrumentation gap. A real WezTerm defect would require independent reproduction."
	pair:        _example
}
