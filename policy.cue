package desktop

import "list"

wire: [string]: _
controls: {
	STREAM_CONTROL_READY:      1
	STREAM_CONTROL_DISCONNECT: 2
	...
}

#Stream: {
	reqNames: ["control"]
	resNames: [...string]
	path:     string
	client:   true
	server:   true
	input:    string
	output:   string
	request: control: {number: 1, type: ".pinnacle.signal.v1.StreamControl", repeated: false}
	response: {
		window_id: {number: 1, type: "TYPE_UINT32", repeated: false}
		...
	}
}
#Privacy: {retain_title: false, retain_app_id: false, ...}
#Local:   {destination: "local", persist: false, ...}
profile:  #Privacy & #Local & close({retain_title: bool, retain_app_id: bool, destination: string, persist: bool})
signals: {
	WindowFocused:   "window.focused"
	WindowCreated:   "window.created"
	WindowDestroyed: "window.destroyed"
}
checked: {
	for method, label in signals {
		"\(method)": #Stream & wire[method] & {
			resNames: list.Contains("window_id")
			path:     "/pinnacle.signal.v1.SignalService/\(method)"
			input:    ".pinnacle.signal.v1.\(method)Request"
			output:   ".pinnacle.signal.v1.\(method)Response"
		}
	}
}
_max: 4294967295
#Event: close({
	kind:      or([for _, label in signals {label}])
	window_id: int & >=0 & <=_max
})
