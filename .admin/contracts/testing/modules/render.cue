@experiment(functions)

package modules

import (
	"list"
	"strings"
)

// Explicit-file mode consumes just this renderer and a sorted JSON snapshot.
// No references to the source package, private helpers or an issue body.
#RenderFn: func(plan: {...}) -> string
_render: func(plan: {...}) -> string: {
	let p = plan
	let src = p.source
	let issue = "\(src.repository)/issues"
	let s = p.strategy
	let n = s.counts
	let c = p.coverage
	let r = p.replay
	let f = p.fixture
	let q = p.qualification
	let link = "\(src.repository)/blob/main"
	let adapters = strings.Join([for a in p.adapters {"| \(a.phase) | \(a.tool) | \(a.purpose) |"}], "\n")
	let scenarios = strings.Join([for row in p.scenarios {
		let names = list.SortStrings([for key, _ in row.cases {key}])
		let cases = strings.Join([for key in names {"`\(key)` → `\(row.cases[key])`"}], ", ")
		"| `\(row.id)` (\(row.component)) | \(row.when) \(cases) | \(row.check) |"
	}], "\n")
	let rules = strings.Join([for rule in s.rules {"| \(rule.check) | \(rule.onFailure) | \(rule.condition) |"}], "\n")
	let edges = strings.Join([for edge in c.transitions {
		let parts = strings.Split(edge, ":")
		"| \(parts[0]) | \(parts[1]) | \(parts[2]) |"
	}], "\n")
	let results = strings.Join([for row in p.reference.cases {
		let x = row.input
		let findings = strings.Join([for hit in row.result.findings {"#\(hit.umbrella) \(hit.mode)"}], ", ")
		"| \(x.invariant) / \(x.fault) | \(row.result.expected) | \(x.actual) | \(x.capture) | \(x.detector) | \(row.result.disposition) \(findings) |"
	}], "\n")
	let owners = p.package.catalog
	let files = list.SortStrings([for name, _ in owners {name}])
	let fragments = strings.Join([for name in files {"| `\(name)` | `\(owners[name])` |"}], "\n")
	"""
		# \(p.title)

		[Issue #\(src.issue)](\(issue)/\(src.issue)) · [OTel-Native #\(src.parent)](\(issue)/\(src.parent)) · [OTel-Exposed #\(src.desktop)](\(issue)/\(src.desktop)) · [Controller #\(src.controller)](\(issue)/\(src.controller))

		**Status** — \(p.status), revision \(p.revision). The `\(p.profile)` profile uses architecture revision \(src.architectureRevision).

		\(p.goal)

		\(p.scope)

		## Reconstruct and verify

		From `\(p.package.path)` with CUE \(p.package.language) and Python 3.12, run

		```sh
		cue vet -c ./...
		cue export . -e testing
		cue export . -e evaluation
		cue export . -e proposal --out text
		python3 -B scripts/check.py
		```

		The [module template](../template/) projects `\(p.package.fragments)/architecture.cue` into `\(p.package.entrypoint)`. After editing fragments, run `cue fmt ./modules` and `python3 -B scripts/project.py --write`. The checks rebuild this document from sorted JSON and the standalone renderer. No live service is required.

		## Test adapters

		These are implementation targets. The package supplies the reference functions and offline checks.

		| Phase | Adapter | Responsibility |
		| --- | --- | --- |
		\(adapters)

		## Controller simulation

		The model starts in `\(s.initial)` with `liveDispatchEnabled` set to `\(s.liveDispatchEnabled)`.

		\(s.sampling)

		- Actions include \(strings.Join(s.actions, ", ")). The allowlist contains \(strings.Join(s.allow, ", ")).
		- Phases include \(strings.Join(s.phases, ", ")). Lock states include \(strings.Join(s.locks, ", ")).
		- Binary axes include \(strings.Join(s.booleans, ", ")).

		| Model inputs | Deny | No-op | Busy | Enqueue |
		| ---: | ---: | ---: | ---: | ---: |
		| \(n.total) | \(n.deny) | \(n.noop) | \(n.busy) | \(n.enqueue) |

		### First failed admission guard

		| Guard | Result | Condition |
		| --- | --- | --- |
		\(rules)

		### After admission

		\(strings.Join([for rule in s.execution {"- \(rule)"}], "\n"))

		### Controller transitions

		| From | Event | To |
		| --- | --- | --- |
		\(edges)

		## Scenarios and invariants

		| Invariant and owner | Preconditions and expected effects | Independent check |
		| --- | --- | --- |
		\(scenarios)

		## \(f.application) presentation fixture

		The [signal policy](\(link)/\(p.signals.source)) projects to `\(strings.Join(p.signals.projections, "` and `"))`. Each event carries `\(p.signals.attribute.key)` as an \(p.signals.attribute.type) in \(p.signals.attribute.min)–\(p.signals.attribute.max). Raw capture retention is `\(p.signals.retain)`.

		\(f.method)

		\(f.comparison)

		| \(f.status) run | Marker in buffer | Frame | Window events |
		| --- | --- | --- | --- |
		| Control | \(f.pair.control.markerInBuffer) | \(f.pair.control.frame) | \(strings.Join(f.pair.control.events, ", ")) |
		| Injection | \(f.pair.injected.markerInBuffer) | \(f.pair.injected.frame) | \(strings.Join(f.pair.injected.events, ", ")) |

		The reference result is `\(f.pair.verdict)`. \(f.minimum)

		\(f.limit)

		## Findings and replay

		Native components (\(strings.Join(p.findings.nativeComponents, ", "))) route to #\(src.parent). Desktop components (\(strings.Join(p.findings.desktopComponents, ", "))) route to #\(src.desktop).

		\(strings.Join([for rule in p.findings.rules {"- \(rule)"}], "\n"))

		Recipe v\(r.version) uses stage `\(r.stage)`. The fingerprint is `\(strings.Join(r.fingerprint, "/"))`. Minimum clean matches are \(r.minCleanMatches). Publication is `\(r.publish)` and raw retention is `\(r.retainRaw)`.

		\(strings.Join([for rule in r.rules {"- \(rule)"}], "\n"))

		### Synthetic routing examples

		| Invariant / fault | Expected | Readback | Capture | Detector | Result |
		| --- | --- | --- | --- | --- | --- |
		\(results)

		## Evidence and qualification

		For `\(q.symbol)` the `\(q.source)` adapter uses `\(q.gate)` with a proposed \(q.policy.maxAgeSeconds)-second freshness window. Required summaries cover \(strings.Join(q.policy.checks, ", ")).

		\(strings.Join([for rule in q.rules {"- \(rule)"}], "\n"))

		## Evaluation

		Track \(len(c.transitions)) edges and \(len(c.invariants)) critical invariants in separate \(strings.Join(c.scopes, ", ")) reports. Require \(c.required.transitionPercent)% transition coverage and \(c.required.invariantPercent)% invariant coverage. Allow \(c.required.unauthorizedMutations) unauthorized mutations, \(c.required.disclosures) prohibited disclosures and \(c.required.duplicateCandidates) duplicate candidates per fingerprint in a run.

		Initial calibration targets are at least \(c.calibration.detectionMinPercent)% detection and at most \(c.calibration.falsePositiveMaxPercent)% false positives.

		\(strings.Join([for note in c.accounting {"- \(note)"}], "\n"))

		## Acceptance criteria

		\(strings.Join([for criterion in p.acceptance {"- [ ] \(criterion)"}], "\n"))

		## Public interface

		| Export | Owning fragment |
		| --- | --- |
		\(fragments)
		"""
}
#Render: #RenderFn & _render
