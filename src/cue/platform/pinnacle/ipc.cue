package pinnacle

import "list"

// Reviewed methods only. Validate against upstream descriptors with
// tests/check_pinnacle_wire.py. The three telemetry streams live in policy.cue.
_services: [
	{pkg:     "pinnacle.v1"
		service: "PinnacleService"
		calls:   ["Backend", "Keepalive", "Quit", "ReloadConfig"]},
	{pkg:     "pinnacle.input.v1"
		service: "InputService"
		calls: ["Bind", "SetBindProperties", "GetBindInfos", "EnterBindLayer", "GetBindLayerStack",
			"KeybindStream", "MousebindStream", "KeybindOnPress", "MousebindOnPress",
			"GetDevices", "GetDeviceInfo", "GetDeviceCapabilities", "SetDeviceLibinputSetting"]},
	{pkg:     "pinnacle.window.v1"
		service: "WindowService"
		calls: ["GetWindows", "GetFocused", "GetWindowsInDir", "GetLayoutMode", "GetLoc", "GetSize",
			"GetTagIds", "GetTitle", "GetAppId", "SetFocused", "SetMaximized", "SetFullscreen",
			"SetFloating", "Close", "Raise", "MoveToOutput", "MoveGrab", "ResizeGrab", "MoveToTag", "WindowRule"]},
	{pkg: "pinnacle.output.v1", service: "OutputService", calls: [
		"GetOutputs", "GetEnabled", "Focus", "GetOutputFocused", "GetOutputsInDir",
		"GetModes", "SetMode", "GetScale", "SetScale", "GetOutputLoc", "SetLoc", "GetLogicalSize",
	]},
	{pkg: "pinnacle.process.v1", service: "ProcessService", calls: ["Spawn", "WaitOnSpawn"]},
	{pkg: "pinnacle.tag.v1", service: "TagService", calls: ["Add", "SetActive", "GetOutputName", "GetActive"]},
	{pkg: "pinnacle.layout.v1", service: "LayoutService", calls: ["Layout"]},
	{pkg: "pinnacle.signal.v1", service: "SignalService", calls: ["OutputConnect", "OutputPointerEnter", "InputDeviceAdded"]},
]
_empty: ["Quit", "ReloadConfig", "SetBindProperties", "EnterBindLayer", "KeybindOnPress",
	"MousebindOnPress", "SetDeviceLibinputSetting", "SetFocused", "SetMaximized", "SetFullscreen", "SetFloating",
	"Close", "Raise", "MoveGrab", "ResizeGrab", "MoveToTag", "SetActive", "SetMode", "SetScale", "SetLoc"]
_bidi: ["Keepalive", "Layout", "OutputConnect", "WindowRule", "OutputPointerEnter", "InputDeviceAdded"]
#IPC: {
	// Deterministic FileDescriptorSet digest, see tests/check_pinnacle_wire.py.
	descriptorSha256: "9930e05341b5eff865e9ff45391708c45baf5a39318428d66fd80008431325fe"
	transport:        "unix"
	socketEnv:        "PINNACLE_GRPC_SOCKET"
	operations: {
		for s in _services for id in s.calls {
			let name = *{GetWindows: "Get", GetOutputs: "Get", GetOutputFocused: "GetFocused", GetOutputLoc: "GetLoc"}[id] | id
			(id): {
				path:    "/\(s.pkg).\(s.service)/\(name)"
				request: "\(s.pkg).\(name)Request"
				if list.Contains(_empty, id) {response: "google.protobuf.Empty"}
				if !list.Contains(_empty, id) {response: "\(s.pkg).\(name)Response"}
				clientStreaming: list.Contains(_bidi, id)
				serverStreaming: clientStreaming || list.Contains(["KeybindStream", "MousebindStream", "WaitOnSpawn"], id)
			}
		}
	}
}
