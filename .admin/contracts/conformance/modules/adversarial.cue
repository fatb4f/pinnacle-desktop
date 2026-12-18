@experiment(functions)

package modules

import "encoding/json"

#AtLimit:  {kind!: #Event.kind, window_id!: #Event.window_id & 4294967295}
#Overflow: {kind!: "window.focused", window_id!: 4294967296}

#OverflowOfFn: func(control: #AtLimit) -> #Overflow

_overflowOf: func(control: #AtLimit) -> #Overflow: {
	kind:      control.kind
	window_id: control.window_id + 1
}

#OverflowOf: #OverflowOfFn & _overflowOf

pair: {
	invariant: "window_id must fit an unsigned 32-bit integer"
	mutation:  "increment-at-uint32-limit"
	control:   #AtLimit & #Event & {window_id: 4294967295}
	probe:     #OverflowOf(control)
	inputs: {
		control: json.Marshal(pair.control)
		probe:   json.Marshal(pair.probe)
	}
}
