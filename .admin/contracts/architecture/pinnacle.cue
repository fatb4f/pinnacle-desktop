package architecture

#Domain: {
	id:     "session" | "input" | "focus" | "ipc" | "binds.groups" | "binds.layers" | "binds.keys" | "windows.navigation" | "processes"
	wiki:   #Text
	source: #Text
	rule:   #Text
}
#Pinnacle: {
	audit: {
		repository: "https://github.com/pinnacle-comp/pinnacle"
		branch:     "main"
		revision:   "12d0241ea6ef612d7e31596e4b2efb4c38565e83"
		date:       "2026-12-16"
		basis:      "Pinned wiki, Rust API and compositor implementation. The earlier v0.2.0 documentation links were superseded."
		source:     "pinnacle-main-contract.zip"
		sha256:     "2cc84644fd80dd4d9a46932382e24caa9a7179318c017982be5c94fc95ccc8ad"
		qualification: {
			kind:          "historical preview"
			pythonPassed:  27
			pythonTotal:   27
			maskPairs:     531441
			disagreements: 0
			passed:        ["source audit", "Python semantic checks", "deterministic projection", "TOML and D-Bus XML parsing"]
			untested:      ["original CUE module", "Rust compilation", "nested compositor integration"]
			installed:     false
		}
	}
	domains: [...#Domain]
	compatibility: {
		reviewedRevision:                  audit.revision
		requireMatchedClientAndCompositor: true
		qualified:                         false
		verification:                      [...#Text]
		// tests/pins.py uses the same descriptor selection as the desktop.
		// Matching individual RPCs does not imply interchangeable descriptors.
		wire: {
			release: {
				revision:         "c41cae17df9f2d7acb3f51d6309952ad45687cd1"
				version:          #Repository.apiVersion
				descriptorSha256: "9930e05341b5eff865e9ff45391708c45baf5a39318428d66fd80008431325fe"
			}
			reviewed: {
				revision:         audit.revision
				version:          "0.2.2"
				descriptorSha256: "ec9307018daef469047a49a2b545c0aecf9afdbee952b0376a002cda3f662b1f"
			}
			rustApi:          "0.2.0"
			sharedOperations: 43
			reviewedOnly:     "/pinnacle.tag.v1.TagService/MoveToOutput"
		}
	}
	preview: #Preview
	resilience: {
		crash:         #Text
		hang:          #Text
		blocking:      #Text
		reconcile:     #Text
		targetBudgets: {enqueueMs: 5, asyncRpcMs: 1000, exportMs: 2000, telemetryCapacity: 256}
	}
}
_pinnacle: #Pinnacle & {
	domains: [
		{id: "session", wiki: "usage/important-software", source: "resources/pinnacle-portals.conf", rule: "Declare terminal, panel, notifications, portals, authentication, lock and optional secret services. Check capabilities before launch."},
		{id: "input", wiki: "getting-started/running", source: "api/rust/examples/default_config/main.rs", rule: "Super for native input. Test nested input separately to avoid host conflicts. Normalize keysyms and mouse button codes."},
		{id: "focus", wiki: "usage/focus", source: "api/rust/src/output.rs", rule: "Keep window focus on its current output. Switching outputs requires an explicit action. Pinnacle controls lock and non-window focus."},
		{id: "ipc", wiki: "usage/ipc", source: "api/rust/src/client.rs", rule: "Use PINNACLE_GRPC_SOCKET for native IPC. Only typed, allowlisted operations cross the proposed local D-Bus boundary."},
		{id: "binds.groups", wiki: "configuration/binds", source: "api/rust/src/input.rs", rule: "Resolve every binding to a defined group, description and action capability."},
		{id: "binds.layers", wiki: "configuration/binds", source: "src/api/input/v1.rs", rule: "Map the default layer to the native default. Require an exit from every modal layer and compositor-native quit and reload in each layer."},
		{id: "binds.keys", wiki: "configuration/binds", source: "api/rust/src/input.rs", rule: "Reject overlapping modifier masks within a layer for the same device and code, even across press and release. Disable binds while locked."},
		{id: "windows.navigation", wiki: "configuration/windows", source: "api/rust/src/window.rs", rule: "Use the first eligible geometry-ranked candidate. No candidate means no action. Keep exact app-ID rules local and nonblocking."},
		{id: "processes", wiki: "configuration/processes", source: "api/rust/src/process.rs", rule: "Pinnacle spawns interactive argv directly. Only systemd supervises services. Never launch the same process through both."},
	]
	compatibility: verification: [
		"Reconcile the audited pin with the repository API and descriptor versions before selecting a build.",
		"Validate the original module, generated Rust types and async API adapter against matching pinned sources.",
		"In a nested session test native recovery, input collisions, focus, session ownership, telemetry and rollback before installation.",
	]
	preview: _preview
	resilience: {
		crash:     "A client crash can trigger built-in fallback. Do not assume the intended bindings survived."
		hang:      "A deadlock may leave callbacks unresponsive without triggering fallback. Register native recovery first and retain an independent session recovery path."
		blocking:  "Synchronous wrappers can block and RPC failures can panic. Bound callbacks, prefer deadline-capable async calls and isolate blocking work. Timeout cannot reliably cancel it."
		reconcile: "Subscribe before taking the initial snapshot. On a new epoch discard stale events. Track requested and confirmed layers separately when readback is unavailable."
	}
}
