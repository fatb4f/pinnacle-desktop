@experiment(functions)

package modules

#ResolveFn: func(spec: #Module, symbol: string) -> #Export

// Unknown names fail at the lookup. #Module guarantees one owner per symbol.
_resolve: func(spec: #Module, symbol: string) -> #Export: {
	for _, group in spec.modules for e in group {
		(e.name): e
	}
}[symbol]

#Resolve: #ResolveFn & _resolve
