@experiment(functions)

package modules

// The isolated decoder must never emit, including after successful decoding.
// The integrated record_signal path requires a separate effect contract.
#Expectation: {
	boundary:   "serde-json"
	meaning:    #Meaning
	dispatches: 0
}

#ExpectFn: func(id: int) -> #Expectation

_expect: func(id: int) -> #Expectation: #Expectation & {
	meaning: #Interpret(id)
}

#Expect: #ExpectFn & _expect

// Count only dispatches inside the decode interval. The bracketing events
// must traverse the same logger and reach a separate Collector process.
_native: {
	tools:  _nativeTools
	inputs: pair.inputs
	expected: {
		control: #Expect(pair.control.window_id)
		probe:   #Expect(pair.probe.window_id)
	}
	dispatch: {
		scope:    "desktop.pinnacle"
		kind:     "window.focused"
		canaries: [1, 2]
	}
	observation: {
		scope:  "pinnacle.conformance"
		body:   "decoder.observe"
		fields: ["correlation", "input", "decode", "decoded", "reason", "dispatches", "before", "after"]
	}
}
