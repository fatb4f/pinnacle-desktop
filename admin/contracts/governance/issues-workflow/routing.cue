@experiment(functions)
package issues

// Scope and origin are independent. These are stable identities, never numbers.
#Routes: {
	[string]: {key: "engineering:project:\(id):architecture:umbrella", id: #EntityID, title: #Line, scope: #Line, label: #Line}
	"otel-native": {
		id:    "otel"
		title: "Umbrella · Native OpenTelemetry"
		scope: "Own instrumentation, event contracts, transport, storage and telemetry health."
		label: "umbrella:otel"
	}
	"otel-exposed": {
		id:    "otel-exposed"
		title: "Umbrella · Issues exposed by OpenTelemetry"
		scope: "Track admitted application and desktop symptoms separately from telemetry defects."
		label: "umbrella:otel-exposed"
	}
}
#Route: or([for k, _ in #Routes {k}])
#Line:  string & =~"\\S" & !~"[\\r\\n]" & !~"(?i)^\\s*factory-(schema|issue-key|origin|entity-kind|entity-id):"
#Desired: {
	route!: #Route
	role!:  "umbrella" | "child"
	title!: #Line
	scope!: #Line
	issue!: #TrackerIssue
	if role == "umbrella" {
		issue: {origin: "engineering-intent", key: #Routes[route].key}
	}
	if role == "child" {
		for _, r in #Routes {issue: key: !=r.key}
	}
	if issue.origin == "evidence-derived" {
		resolutionPolicy!: #Line
		if issue.state == "done" || issue.state == "suppressed" {
			resolution!: {
				authority!: issue.admission.authority
				decision!:  #Line
				ref!:       #Line
			}
		}
	}
}
#Identity: close(#IdentityFields)
#IdentityFields: {
	key!:    #IssueKey
	number!: int & >0
	state!:  "open" | "closed"
	...
}
#ObservedIssue: {
	#IdentityFields
	title!:       string
	managedBody!: string
	labels!:      [...#Line]
	parentKey!:   null | #IssueKey
	// Supply the complete original set for evidence records.
	runs!:     [...#Line]
	evidence!: [...#Line]
}
#Snapshot: {
	complete!: bool
	matches!:  [...#ObservedIssue]
	parents!:  [...#Identity]
}
