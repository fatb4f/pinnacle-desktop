@experiment(functions)

package architecture

import "strings"

// The proposed IPC vocabulary is deliberately smaller than the bind registry.
#Direction: "Left" | "Right" | "Up" | "Down"
#ActionID:  "focus_left" | "focus_right" | "focus_up" | "focus_down"
#Mapping: {
	direction: #Direction
	native:    "FocusLeft" | "FocusRight" | "FocusUp" | "FocusDown"
	id:        #ActionID
}
#ProjectFocus: func(d: #Direction) -> #Mapping
_focus: #ProjectFocus & (func(d: #Direction) -> #Mapping: {
	direction: d
	native:    "Focus\(d)"
	id:        "focus_\(strings.ToLower(d))"
})
_directions: ["Left", "Right", "Up", "Down"]
_rows:       [for d in _directions {_focus(d)}]
_ids:        [for row in _rows {row.id}]

#Projections: {
	focus: _rows
	registry: {for row in _rows {
		(row.id): {kind: "focus_window", action: row.native, sameOutput: true}
	}}
	generators: {
		rust:          ["serde-enums", "exhaustive-match", "checked-adapters"]
		python:        ["pydantic-models", "async-client", "typing-stubs"]
		service:       ["dbus-introspection-xml", "systemd-user-units", "otel-config"]
		optionalSteel: ["predicates", "procedure-wrappers"]
	}
	// Semantics use narrower types than their wire carriers. Generate newtypes
	// and checked conversions, never treat any D-Bus string as an ActionID.
	types: {
		actionID:  {rust: "ActionId", python: "Literal", steel: "checked-string", dbus: "s", values: _ids}
		ticket:    {rust: "Ticket", python: "int", steel: "exact-integer", dbus: "t", min: _control.tickets.first, max: _control.tickets.last}
		fresh:     {rust: "bool", python: "bool", steel: "boolean", dbus: "b"}
		procedure: {rust: "local-handle", steel: "procedure", exportable: false}
	}
	bus: {
		scope:     "user"
		interface: "org.host.Desktop"
		path:      "/org/host/Desktop"
		allow:     _ids
		eval:      false
		shell:     false
		methods: {
			GetStatus:      {in: "", out: "tsssb", fields: ["epoch", "phase", "requested_layer", "confirmed_layer", "observation_fresh"]}
			ListBindings:   {in: "", out: "a(ssss)", fields: ["id", "layer", "group", "description"]}
			DispatchAction: {in: types.actionID.dbus, out: types.ticket.dbus, receipt: "accepted", reuseWithinOwner: false}
		}
		signals: ActionCompleted: {signature: "tss", fields: ["ticket", "action_id", "outcome"]}
	}
}
_projections: #Projections

// Closed wire DTOs. Decode the request before adding trusted observations.
#DispatchRequest: {action_id: #ActionID}
#Ticket:          uint64 & >=_control.tickets.first & <=_control.tickets.last
#DispatchReceipt: {ticket: #Ticket}
#Completion: {
	ticket:    #Ticket
	action_id: #ActionID
	outcome:   or(_control.outcomes)
}
