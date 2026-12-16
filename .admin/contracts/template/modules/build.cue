@experiment(functions)

package modules

import "list"

// Recompute both indexes during validation, including on imported JSON.
#Contract: {
	module:  #Module
	exports: list.SortStrings([for _, group in module.modules for e in group {e.name}])
	owners: close({
		for file, group in module.modules for e in group {
			(e.name): file
		}
	})
}

#BuildFn: func(spec: #Module) -> #Contract

_build: func(spec: #Module) -> #Contract: #Contract & {module: spec}

#Build: #BuildFn & _build
