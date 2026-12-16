@experiment(functions)

package modules

import model "example.org/desktop/.admin/contracts/template"

#Architecture: model.#Module & {
	packageName: "wezterm"
	modules: {
		"architecture.cue": [
			{name: "#Architecture", kind: "schema", doc: "WezTerm public declarations and evidence requirements."},
			{name: "contract", kind: "value", doc: "Compiled export catalog and fragment ownership."},
		]
		"profile.cue": [
			{name: "#Config", kind: "schema", doc: "Managed WezTerm options for the Wayland desktop."},
			{name: "#Profile", kind: "schema", doc: "Pinnacle launch, binding and local privacy constraints."},
			{name: "profile", kind: "value", doc: "Single desktop profile tied to the repository's terminal provider."},
			{name: "#RenderFn", kind: "signature", doc: "Project managed options to Lua source."},
			{
				name:      "#Render"
				kind:      "function"
				signature: "#RenderFn"
				promotion: {
					checks:        ["config-load", "wayland-launch", "tab-bar-hidden"]
					maxAgeSeconds: 300
				}
				doc: "Render a candidate WezTerm configuration without installing it."
			},
		]
		"presentation.cue": [
			{name: "#Readback", kind: "schema", doc: "Bounded result of one independent marker check."},
			{name: "#Observation", kind: "schema", doc: "Correlated input, pane and presented-frame readbacks."},
			{name: "#Outcome", kind: "schema", doc: "First missing stage or an inconclusive comparison."},
			{name: "#AssessFn", kind: "signature", doc: "Classify one synthetic probe without accepting terminal contents."},
			{
				name:      "#Assess"
				kind:      "function"
				signature: "#AssessFn"
				promotion: {
					checks:        ["healthy", "input-miss", "pane-miss", "presentation-stall", "inconclusive", "privacy"]
					maxAgeSeconds: 300
				}
				doc: "Compare input receipt, pane text and the visible frame independently."
			},
		]
	}
}

contract: model.#Build(spec: #Architecture)
