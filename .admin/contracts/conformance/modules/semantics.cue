@experiment(functions)

package modules

// A specification over mathematical integers. The oracle never calls
// the mutation, the native decoder or an implementation error formatter.
#Meaning: {
	decode: "accept" | "reject"
	if decode == "accept" {reason: "none"}
	if decode == "reject" {reason: "integer-out-of-range"}
}

#InterpretFn: func(id: int) -> #Meaning

_interpret: func(id: int) -> #Meaning: #Meaning & {
	if id >= 0 && id <= 4294967295 {decode: "accept"}
	if id < 0 || id > 4294967295 {decode: "reject"}
}

#Interpret: #InterpretFn & _interpret
