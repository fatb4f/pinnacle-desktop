@experiment(functions)

package consumer

import (
	model "example.org/desktop/.admin/contracts/template"
	"example.org/desktop/.admin/contracts/template/examples/limit"
)

let lookup = model.#Resolve(spec: limit.#Architecture, ...)

declaration: lookup(symbol: "#Step")
owner:       limit.contract.owners["#Step"]
next:        limit.#Step(level: 97, correction: 8)
