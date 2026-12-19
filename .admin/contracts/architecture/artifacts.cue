package architecture

import (
	"encoding/json"
	"list"
	"strings"
)

architecture: _

// Export these in memory or into a scratch directory. There is no activation
// plan and no reference to this package from the deployed profile.
artifacts: {
	let bus = architecture.projections.bus
	let status = bus.methods.GetStatus
	let dispatch = bus.methods.DispatchAction
	let completed = bus.signals.ActionCompleted
	let bindings = architecture.pinnacle.preview.bindings
	let userUnits = {for name, process in architecture.pinnacle.preview.processes if process.owner == "systemd" {
		(name): process.unit
	}}
	"reference.json": json.Marshal(architecture.verification.reference)
	"bindings.json": json.Marshal([for id in list.SortStrings([for key, _ in bindings {key}]) {
		let b = bindings[id]
		[id, b.layer, b.group, b.description]
	}])
	"service-inputs.json": json.Marshal({
		activate: architecture.pinnacle.preview.activate
		launcher: architecture.client.deployment.command
		systemd:  {scope: bus.scope, units: userUnits}
		telemetry: {
			policy:   architecture.baseline.telemetry
			capacity: architecture.pinnacle.resilience.targetBudgets.telemetryCapacity
			exportMs: architecture.pinnacle.resilience.targetBudgets.exportMs
		}
	})
	// Status and completion have scalar arguments. ListBindings returns a
	// single array of structs, never four parallel output arguments.
	"org.host.Desktop.xml": """
		<node name="\(bus.path)">
		  <interface name="\(bus.interface)">
		    <method name="GetStatus">
		\(strings.Join([for i, name in status.fields {"      <arg name=\"\(name)\" type=\"\(strings.Split(status.out, "")[i])\" direction=\"out\"/>"}], "\n"))
		    </method>
		    <method name="ListBindings">
		      <arg name="bindings" type="\(bus.methods.ListBindings.out)" direction="out"/>
		    </method>
		    <method name="DispatchAction">
		      <arg name="action_id" type="\(dispatch.in)" direction="in"/>
		      <arg name="ticket" type="\(dispatch.out)" direction="out"/>
		    </method>
		    <signal name="ActionCompleted">
		\(strings.Join([for i, name in completed.fields {"      <arg name=\"\(name)\" type=\"\(strings.Split(completed.signature, "")[i])\"/>"}], "\n"))
		    </signal>
		  </interface>
		</node>

		"""
}
