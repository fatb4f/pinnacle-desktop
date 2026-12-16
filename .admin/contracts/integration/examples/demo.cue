@experiment(functions)

package examples

import workflow "example.org/desktop/.admin/contracts/integration"

plan: workflow.#Plan({
	topic:  "contract-model"
	root:   ".admin/contracts/integration"
	layout: "modules"
	target: "offline"
	fragments: [
		{name: "architecture", owns: [".admin/contracts/integration/README.md"], needs: []},
		{name: "topology", owns: [".admin/contracts/integration/examples/demo.cue"], needs: ["architecture"]},
		{name: "promotion", owns: [".admin/contracts/integration/check.py"], needs: ["architecture", "topology"]},
	]
})
