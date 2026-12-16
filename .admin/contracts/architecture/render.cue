package architecture

import "strings"

// This file also works alone with a JSON object containing "architecture".
// It reads no private definitions, issue body, repository files or chat.
architecture: _
proposal: {
	let a = architecture
	let intent = a.intent
	let origin = intent.origin
	let repo = origin.repository
	let old = a.observed
	let b = a.baseline
	let ctl = a.control
	let wire = a.projections.bus
	let x = a.extensions
	let vm = x.steel
	let cv = x.conversion
	let migration = b.migration
	let checks = a.verification.reference
	let names = {
		"serde-enums":            "Serde enums"
		"exhaustive-match":       "exhaustive matches"
		"checked-adapters":       "checked adapters"
		"pydantic-models":        "Pydantic models"
		"async-client":           "an asynchronous client"
		"typing-stubs":           "typing stubs"
		"dbus-introspection-xml": "D-Bus introspection XML"
		"systemd-user-units":     "systemd user units"
		"otel-config":            "OpenTelemetry configuration"
		"predicates":             "predicates"
		"procedure-wrappers":     "procedure wrappers"
		pyo3:                     "PyO3"
		maturin:                  "Maturin"
		rust:                     "Rust"
		cargo:                    "Cargo"
		tokio:                    "Tokio"
	}
	let outputs = {for target, items in a.projections.generators {
		(target): strings.Join([for item in items {names[item]}], ", ")
	}}
	let decisions = strings.Join([for choice in intent.choices {
		"### \(choice.topic)\n\n\(choice.decision) \(choice.reason)\n\n\(choice.tradeoff)"
	}], "\n\n")
	let owners = strings.Join([for name in ["cue", "rust", "pinnacle", "python", "systemd", "otel", "steel"] {
		"| \(name) | \(a.delivery.owners[name]) |"
	}], "\n")
	let flow = strings.Join([for edge in a.delivery.edges {
		"| \(edge.phase) | \(edge.from) → \(edge.to) | \(edge.via) | \(edge.payload) |"
	}], "\n")
	let focus = strings.Join([for item in a.projections.focus {
		"| \(item.direction) | \(item.id) | \(item.native) |"
	}], "\n")
	let methods = strings.Join([for name in ["GetStatus", "ListBindings", "DispatchAction"] {
		let method = wire.methods[name]
		"| \(name) | \(method.in) | \(method.out) |"
	}], "\n")
	let transitions = strings.Join([for source in ["disconnected", "connecting", "registering", "ready", "degraded", "stopping"] for event in ["connect", "connected", "verified", "uncertain", "failure", "newEpoch", "stop", "stopped"] if ctl.transitions[source][event] != _|_ {
		"| \(source) | \(event) | \(ctl.transitions[source][event]) |"
	}], "\n")
	let rules = strings.Join([for i, rule in ctl.admission.rules {
		"\(i+1). \(rule.condition) Failure returns **\(rule.onFailure)**."
	}], "\n")
	let execution = strings.Join([for step in ctl.execution {"- \(step)"}], "\n")
	let gates = strings.Join([for i, step in migration.beforeRemovingExtension {"\(i+1). \(step)"}], "\n")
	let pending = strings.Join([for item in a.verification.runtimePending {"- [ ] \(item)"}], "\n")
	let tests = strings.Join([for item in a.verification.ifSteelEnabled {"- [ ] \(item)"}], "\n")
	"""
		# \(intent.title)

		**\(a.status) · revision \(a.revision) · \(a.profile)**

		[Umbrella #\(origin.umbrella)](\(repo)/issues/\(origin.umbrella)) · [Proposal #\(origin.proposal)](\(repo)/issues/\(origin.proposal)) · [Starting snapshot](\(repo)/tree/\(old.commit))

		\(intent.scope)

		## Why change the architecture?

		\(intent.problem)

		\(intent.objective)

		The repository snapshot targets Pinnacle \(old.apiVersion) and launches \(old.launch). Its \(strings.Join(old.telemetryConsumers, " and ")) consumers use the \(names[old.binding]) extension built with \(names[old.builder]). \(old.adapter).

		## Decisions and alternatives

		\(decisions)

		## Planned generation targets

		| Target | Artifacts |
		| --- | --- |
		| Rust | \(outputs.rust) |
		| Python | \(outputs.python) |
		| Services | \(outputs.service) |
		| Optional Steel | \(outputs.optionalSteel) |

		The proposed baseline requires neither Steel nor a native Python extension. The target uses CUE \(b.contract.language) with the \(b.contract.experiment) experiment. The \(names[b.controller.language]) controller builds with \(names[b.controller.build]) and uses \(names[b.controller.runtime]) and \(b.controller.adminServer). Python uses \(b.admin.runner), \(b.admin.loop) and \(b.admin.client). Native \(strings.Join(b.controller.nativeRecovery, " and ")) remain available independently of the policy worker.

		## Ownership and data flow

		| Component | Authority |
		| --- | --- |
		\(owners)

		| Phase | Direction | Interface | Contents |
		| --- | --- | --- | --- |
		\(flow)

		## First operation — directional focus

		The proposed \(wire.scope) bus service \(wire.interface) at \(wire.path) exposes three methods. This is a Host interface. Pinnacle retains its own native API.

		| Method | Input signature | Output signature |
		| --- | --- | --- |
		\(methods)

		GetStatus reports \(strings.Join(wire.methods.GetStatus.fields, ", ")). ListBindings returns rows of \(strings.Join(wire.methods.ListBindings.fields, ", ")). Listing a binding grants no right to dispatch it. Shell commands and arbitrary evaluation are excluded.

		| Direction | Allowed wire ID | Native action |
		| --- | --- | --- |
		\(focus)

		For example, a simulated request for \(checks.mapping[0].id) maps to \(checks.mapping[0].native). With a fresh, authorized snapshot and a valid target, the admission decision is **\(checks.cases[checks.mapping[0].id])**. A stale epoch yields **\(checks.cases.stale)**. A cross-output target yields **\(checks.cases.crossOutput)**.

		**Current dispatch gate — \(checks.liveGate).** \(ctl.admission.precondition) \(ctl.admission.source) \(ctl.admission.semantics)

		\(rules)

		\(ctl.admission.receipt) ActionCompleted carries \(strings.Join(wire.signals.ActionCompleted.fields, ", ")) with signature \(wire.signals.ActionCompleted.signature). Terminal outcomes are \(strings.Join(ctl.outcomes, ", ")).

		\(execution)

		### Controller lifecycle

		| From | Event | To |
		| --- | --- | --- |
		\(transitions)

		Telemetry uses \(b.telemetry.protocol) at \(b.telemetry.endpoint). Drop and count excess events. Keep only \(strings.Join(b.telemetry.attributes, ", ")). Exclude titles and app IDs. Telemetry never triggers an action.

		## Deferred policy runtime

		\(vm.interface.meaning) A deterministic policy must match the reference result. An adaptive policy may choose any currently admissible action. \(vm.interface.reloadRule) Use a \(vm.execution.ownership) worker and reject reentrant calls. Keep the VM off the input path. Isolate or disable evaluation if hard resource limits cannot be enforced.

		Use \(strings.Join(cv.native, " and ")) for values and \(cv.registration) to register Rust procedures. Distinguish symbols from strings, lists from vectors, void from null and exact from inexact numbers. Copy supported values. Reject cycles, non-finite numbers, wire overflow and unsupported values. Limit depth to \(cv.maxDepth) and total elements to \(cv.maxElements). Check handle owner and generation inside the VM. Never send handles over D-Bus. \(cv.when)

		## Migration and rollback

		\(gates)

		Keep one compositor configuration owner during cutover. Restore the previous launch and telemetry path if recovery, observed focus or telemetry regresses. **Ready to remove the existing extension — \(migration.removeExistingExtension).**

		## Verification

		The synthetic reference covers \(checks.counts.mappings) mappings, \(checks.counts.dispatch) admission cases and \(checks.counts.policyChecks) policy cases. These checks establish expected results only.

		\(pending)

		If Steel is enabled

		\(tests)

		## Reproduce this document

		From the architecture directory with the pinned CUE version, run

		    cue vet -c .
		    cue export . -e architecture
		    cue export . -e proposal --out text > README.md
		    python3 verify.py

		The verifier also renders the exported JSON in isolation and checks the result against this file.

		[CUE functions](\(origin.sources.functions)) · [Serde data model](\(origin.sources.serde)) · [Steel runtime values](\(origin.sources.steel))
		"""
}
