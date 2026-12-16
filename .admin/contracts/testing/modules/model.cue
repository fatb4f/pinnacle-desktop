@experiment(functions)

package modules

import arch "example.org/desktop/.admin/contracts/architecture"

// The exported plan is the entire input to #Render. Preserve decisions,
// boundaries and negative cases alongside the finite domains.
#Plan: {
	revision: 1
	status:   "proposed"
	title:    "Generate reproducible OTel issue candidates with CUE, Hypothesis and fault injection"
	source: {
		repository:           arch.architecture.intent.origin.repository
		issue:                6
		parent:               4
		desktop:              5
		controller:           2
		architectureRevision: arch.architecture.revision
	}
	profile: "arch-wayland-pinnacle" & arch.architecture.profile
	goal:    "Find failures before routine use, shrink them and determine whether telemetry and detection rules expose them. Produce review candidates without giving the runner permission to publish."
	scope:   "Keep one desktop profile. All reference examples run offline. Live dispatch stays disabled until the controller prerequisites, including verified lock observation, have been met."
	package: {
		path:       ".admin/contracts/testing"
		language:   #Architecture.language
		entrypoint: #Architecture.entrypoint
		fragments:  #Architecture.moduleDirectory
		catalog:    contract.owners
	}
	reference: evaluation
	strategy:  _strategy
	scenarios: _scenarios
	signals:   _signals
	fixture:   _fixture
	coverage:  _coverage
	adapters: [
		{tool: "Hypothesis", phase: "first", purpose: "Project typed action domains and preconditions into Python state machines. Generate healthy controls, valid sequences and invalid inputs. Use Hypothesis target() to maximize queue depth and unmatched expected observations in the deterministic model."},
		{tool: "Rust proptest", phase: "first", purpose: "Project the same domains into Rust. Compare both adapters with CUE and independently authored fixtures and readback to catch shared generator errors."},
		{tool: "Isolated OTLP receiver", phase: "first", purpose: "Compare captured records with the Python and Rust projections. Check event names, attribute types, allowlists, delivery and privacy."},
		{tool: "Weaver live-check", phase: "first", purpose: "Evaluate semantic conformance against a registry projected from CUE. Keep the detector independent of the state probe."},
		{tool: "Shuttle", phase: "later", purpose: "Control Rust interleavings and preserve replayable schedules where supported."},
		{tool: "telemetrygen", phase: "later", purpose: "Exercise Collector load and outage recovery in isolation."},
		{tool: "Nested Pinnacle", phase: "later", purpose: "Exercise real application behavior in a disposable session with separate end-to-end readback."},
	]
	findings: {
		nativeComponents:  _native
		desktopComponents: ["controller", "wezterm"]
		rules: [
			"Compare the expected outcome for the injected fault, independent readback, isolated OTLP capture and detector verdict. An unavailable observation or an unconfirmed injection is inconclusive. A correctly handled injection passes.",
			"Route instrumentation gaps, transport failures, missed detections and false alarms to the native umbrella. Missing telemetry alone cannot establish an application defect.",
			"Route independently verified desktop violations to the exposed umbrella only with corroborating telemetry. Cross-link separate fixes when a detector also misses the violation.",
		]
	}
	replay: {
		stage:           "replay"
		version:         1
		minCleanMatches: _minimum
		fingerprint:     ["component", "invariant", "mode"]
		publish:         false
		retainRaw:       false
		rules: [
			"Shrink the failing sequence. Save bounded actions, zero-based fault step, invariant, expected and actual outcomes, contract and artifact digests, private evidence references and the concurrency schedule when available.",
			"Replay from a clean state. Count attempts and exact fingerprint matches. Require at least three consistent clean reproductions of the same fingerprint. Keep intermittent results for review.",
			"Emit one review candidate per fingerprint per run. Never file during exploration, shrinking or replay. Keep raw telemetry, machine identifiers, session data and terminal contents private.",
		]
	}
	qualification: {
		policy: _checks
		symbol: "#Classify"
		source: "trusted-job"
		gate:   "template.#Gate"
		rules: [
			"Separate exploration and replay from qualification. A trusted job pins the package, function, contract and artifact digests and fresh run ID. It authenticates the observer and supplies the clock.",
			"Require one fresh successful summary span per declared check. Reject missing, extra, stale, duplicate, failed or misbound evidence. Neither a replay fixture nor an untrusted OTLP record can qualify a build.",
			"Eligibility permits review only. This contract cannot authenticate a caller, publish an issue, enable dispatch or deploy an artifact.",
		]
	}
	acceptance: [
		"Vet the package, regenerate its public interface and proposal without drift and independently enumerate the controller model.",
		"Exercise every declared transition and critical invariant. Report unreachable states separately for each scope.",
		"Demonstrate a behavioral violation, a blind spot and a missed detection with controlled fixtures and healthy controls.",
		"Replay a minimized deterministic counterexample three times from clean state and retain intermittent results for review.",
		"Check routing, redaction and deduplication without publishing issues.",
		"Report detection and false positives with sample sizes, coverage and every breach of a zero-tolerance requirement.",
	]
}

testing:  #Plan
proposal: #Render(testing)
