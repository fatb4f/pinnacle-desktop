package architecture

import (
	"strings"
	"list"
)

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
	let client = a.client
	let deploy = client.deployment
	let pin = a.pinnacle
	let upstream = pin.audit
	let audit = upstream.qualification
	let preview = pin.preview
	let safety = pin.resilience
	let budget = safety.targetBudgets
	let root = "\(upstream.repository)/blob/\(upstream.revision)"
	let comparisons = strings.Join([for item in client.assessment.ratings {
		"| \(item.criterion) | \(item.rust) | \(item.lua) |"
	}], "\n")
	let domains = strings.Join([for d in pin.domains {
		"| [\(d.id)](\(root)/wiki/\(d.wiki).md) | [\(d.source)](\(root)/\(d.source)) | \(d.rule) |"
	}], "\n")
	let crates = strings.Join([for dep in client.candidates {
		"| \(dep.crate) | \(dep.purpose) |"
	}], "\n")
	let layout = strings.Join([for file in client.layout {
		"| \(file.path) | \(file.purpose) |"
	}], "\n")
	let layers = strings.Join([for change in preview.modal.transitions {
		"| \(change.from) | \(change.binding) | \(change.to) |"
	}], "\n")
	let processRows = strings.Join([for name in list.SortStrings([for name, _ in preview.processes {name}]) {
		let proc = preview.processes[name]
		"| \(name) | \(proc.owner) | \(*proc.unit | proc.argv[0]) |"
	}], "\n")
	let qualify = strings.Join([for condition in pin.compatibility.verification {"- \(condition)"}], "\n")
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

		## Why Rust over Lua for Pinnacle?

		\(client.decision)

		\(client.transport) \(client.tradeoff) Lua remains optional for \(strings.Join(client.lua.uses, " and ")).

		These scores are the original design estimates out of \(client.assessment.maximum). No benchmark was run.

		| Criterion | Rust | Lua |
		| --- | --- | --- |
		\(comparisons)

		### Build and launch

		Build ahead of time with \(deploy.lockfile). Have Pinnacle run the compiled client from \(deploy.launcher) without invoking Cargo at login. Resolve the placeholder to the actual absolute executable path before use.

		    run = ["\(deploy.command[0])"]

		CUE projects \(deploy.manifest). \(deploy.valueOnly) \(deploy.rebuild) \(deploy.fallback)

		The following paths describe the proposed layout. Reuse existing modules where their roles coincide.

		| Path | Role |
		| --- | --- |
		\(layout)

		| Candidate crate | Role |
		| --- | --- |
		\(crates)

		## Pinnacle source and scope

		The [\(upstream.branch) audit snapshot](\(upstream.repository)/commit/\(upstream.revision)) is pinned to \(upstream.revision). \(upstream.basis) The repository's \(old.apiVersion) implementation remains a separate reference. Compatibility with the proposed client is unverified.

		| Wiki topic | Pinned source | Contract |
		| --- | --- | --- |
		\(domains)

		### Provisional input and session example

		The audit preview contains \(len(preview.bindings)) bindings and \(len(preview.actions)) actions. Only \(len(wire.allow)) focus IDs are exposed for dispatch. This is an inactive test fixture for a single desktop. It does not supersede the repository's bindings, application choices or tag layout.

		The modal state machine starts in \(preview.modal.initial) and runs independently of controller health. Super+n enters navigation. Unmodified Escape exits. H/J/K/L select left/down/up/right within an output. Shift selects an output instead. Both layers retain native Ctrl+Super+r for reload and Ctrl+Shift+Super+q for quit.

		| From | Binding | To |
		| --- | --- | --- |
		\(layers)

		Super, Shift, Ctrl, Alt, ISO Level 3 and ISO Level 5 each have required, forbidden and ignored states. An ignored modifier matches either value. Two registrations with the same layer, device and code conflict if any physical modifier state satisfies both masks.

		The preview uses \(len(preview.tags)) tags, \(preview.layout), Xwayland compatibility and no initial window rules. Its replaceable examples include Alacritty, Waybar and Mako. Unit names below are placeholders.

		| Process | Owner | Command or unit |
		| --- | --- | --- |
		\(processRows)

		### Runtime failure and qualification

		\(safety.crash) \(safety.hang)

		\(safety.blocking) \(safety.reconcile)

		Initial budget targets are \(budget.enqueueMs) ms for callback enqueue, \(budget.asyncRpcMs) ms for deadline-capable RPCs and \(budget.exportMs) ms for telemetry export with a queue of \(budget.telemetryCapacity). These limits require host measurements.

		The original \(upstream.source) recorded \(audit.pythonPassed)/\(audit.pythonTotal) Python policy cases and \(audit.maskPairs) modifier comparisons with \(audit.disagreements) disagreements. Reproducible preview generation and TOML/XML parsing passed. The archive reported these checks as pending — \(strings.Join(audit.untested, ", ")). This document's CUE checks cover the architecture package only.

		\(qualify)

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
