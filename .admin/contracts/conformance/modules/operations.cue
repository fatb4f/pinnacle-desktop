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
