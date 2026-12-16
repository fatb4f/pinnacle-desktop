package modules

import "list"

_checkName: string & =~"^[a-z][a-z0-9_.-]{0,63}$"
_digest:    string & =~"^sha256:[0-9a-f]{64}$"
_nanos:     int & >0 & <=18446744073709551615

// Declared by the function owner. A caller cannot reduce the required checks.
#PromotionPolicy: {
	checks!:        [_checkName, ..._checkName] & list.UniqueItems()
	maxAgeSeconds!: int & >0
}

// A release job fixes this identity before the observer runs.
#Binding: {
	packageName!:    string & =~"^[a-z][a-z0-9_]*$"
	symbol!:         #Definition
	contractDigest!: _digest
	artifactDigest!: _digest
	runId!:          string & =~"^[A-Za-z0-9_-]{1,96}$"
}

// Small normalized projection of one completed OTLP check span.
#SpanEvidence: {
	binding!: #Binding
	check!:   _checkName
	traceId!: string & =~"^[0-9a-f]{32}$" & !~"^0+$"
	spanId!:  string & =~"^[0-9a-f]{16}$" & !~"^0+$"
	startNs!: _nanos
	endNs!:   _nanos
	status!:  0 | 1 | 2
	passed!:  bool
}

// Disk measurements and the evaluation clock are independent of the spans.
#Review: {
	target!: #Binding
	measured!: {
		contractDigest!: _digest
		artifactDigest!: _digest
	}
	nowNs!: _nanos
	spans!: [...#SpanEvidence]
}
