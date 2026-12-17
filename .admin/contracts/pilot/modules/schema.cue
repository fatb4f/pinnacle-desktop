@experiment(functions)

package modules

import "list"

// Pilot 11. The provider projects each native relation twice, from opposite
// endpoints, with identical direction. Sorting never removes duplicates.
#Edge: {
	kind!:   "parent" | "blocks"
	source!: int
	target!: int
}
#Issue: {
	number!:    int
	id!:        int
	node!:      string
	title!:     string
	body!:      string
	state!:     string
	labels!:    [...int]
	milestone!: int
	pr!:        bool
}
#Label: {
	id!:   int
	node!: string
	name!: string
}
#Milestone: {
	id!:      int
	node!:    string
	number!:  int
	title!:   string
	state!:   string
	members!: [...int]
}
#Identity: {
	issues!:     [...#Issue]
	labels!:     [...#Label]
	milestones!: [...#Milestone]
}
#Snapshot: {
	complete!: bool
	errors!:   [...string]
	revision!: string
	identity!: #Identity
	forward!:  [...#Edge]
	reverse!:  [...#Edge]
}

// Hashes identify ordered native records without admitting conversation text
// to the planner. Intent is separately approved by the operator.
#Message: {
	id!:     string
	role!:   string
	digest!: string
}
#Provenance: {
	thread!:   string
	project!:  string
	title!:    string
	complete!: bool
	matches!:  int
	turns!:    int
	status!:   string
	messages!: [...#Message]
	intent!:   string
}

// Message-page receipts are independent of the trusted content. Repartitioning
// a complete delivery must not change the identity of the approved turn.
#Page: {
	cursor!: string
	next!:   string
	ids!:    [...string]
}

// Private, out-of-band approval for a particular source and edge scope.
// Never issue a grant from observed content. Zero grants means read only.
#Grant: {
	source!:    #Provenance
	additions!: [...#Edge]
}
#Request: {
	snapshot!: #Snapshot
	observed!: #Provenance
	trusted!:  #Provenance
	pages!:    [...#Page]
	grants!:   [...#Grant]
}
#Plan: {
	verdict!: "pass" | "repair" | "hold"
	changes!: [...#Edge]
}

// The only permitted transitions add missing links in prerequisite order.
// Existing membership, label and body drift always requires review.
edges: [
	{kind: "parent", source: 10, target: 11},
	{kind: "parent", source: 11, target: 12},
	{kind: "parent", source: 11, target: 13},
	{kind: "parent", source: 11, target: 14},
	{kind: "blocks", source: 12, target: 13},
	{kind: "blocks", source: 12, target: 14},
	{kind: "blocks", source: 13, target: 14},
]
ports: {
	Reader:   {read: {inputs: {}, output: "Snapshot"}, independent: {inputs: {}, output: "Snapshot"}}
	Executor: {apply: {inputs: {edge: "Edge"}, output: "None"}}
}

// Native IDs and cursors are opaque tokens. Exclude Unicode separators,
// controls and invisible formatting characters, including zero-width spaces.
_token: "^[^\\p{Z}\\p{C}]+$"

#ValidateDiscoveryFn: func(r: #Request) -> bool
_discovery: func(r: #Request) -> bool: {
	let s = r.snapshot
	let ids = s.identity
	let source = r.observed
	let cursors = [for p in r.pages {p.cursor}]
	let delivered = [for p in r.pages for id in p.ids {id}]
	let chain = [for p in r.pages {p.next}]
	let expected = [for i, p in r.pages if i > 0 {p.cursor}, ""]
	let badPages = [for i, p in r.pages if len(p.ids) == 0 ||
		(i == 0 && p.cursor != "") || (i > 0 && p.cursor !~ _token) {i}]
	result: s.complete && len(s.errors) == 0 && s.revision =~ _token &&
		list.UniqueItems(cursors) && len(badPages) == 0 &&
		chain == expected && delivered == [for m in source.messages {m.id}] &&
		len(delivered) == 2 &&
		len(ids.issues) == len(pins.issues) && len(ids.labels) == len(pins.labels) &&
		len(ids.milestones) == len(pins.milestones) &&
		source.complete && source.matches == 1 && source.turns == 1 &&
		source.status == "completed"
}.result
#ValidateDiscovery: #ValidateDiscoveryFn & _discovery

#ValidateIdentityFn: func(r: #Request) -> bool
_identity: func(r: #Request) -> bool: {
	let t = r.trusted
	let bad = [for m in t.messages if m.id !~ _token || m.digest !~ "^[0-9a-f]{64}$" {m}]
	result: r.snapshot.identity == pins && r.observed == t &&
		t.thread =~ _token && t.project =~ _token && t.title == "Host | Pilot | Governance" &&
		t.intent =~ "^[0-9a-f]{64}$" &&
		[for m in t.messages {m.role}] == ["user", "assistant"] &&
		list.UniqueItems([for m in t.messages {m.id}]) && len(bad) == 0
}.result
#ValidateIdentity: #ValidateIdentityFn & _identity

#ValidateGraphFn: func(s: #Snapshot) -> bool
_graph:           func(s: #Snapshot) -> bool: s.forward == s.reverse && list.UniqueItems(s.forward) && len([for e in s.forward if !list.Contains(edges, e) {e}]) == 0
#ValidateGraph:   #ValidateGraphFn & _graph

// Public GitHub identifiers and SHA-256 body digests. No conversation IDs.
pins: #Identity & {
	"issues": [
		{
			"number": 10
			"id":     7066133771
			"node":   "I_kwDOWWHq_c8AAAABpSylCw"
			"title":  "Pilot:Umbrella"
			"body":   "e3a31905209e9b06a4d860ddab8b2d4d2f1b8ba934c91cb0f227dc4763446b61"
			"state":  "open"
			"labels": [
				13509180042,
				13509180104,
				13509180275,
				13509180355,
			]
			"milestone": 0
			"pr":        false
		},
		{
			"number": 11
			"id":     7066133976
			"node":   "I_kwDOWWHq_c8AAAABpSyl2A"
			"title":  "Pilot:Implementation"
			"body":   "f4c2d9ba6e359875450e24c196fcfe9b5f17ec5cc72f6696050bd7ebbbf95097"
			"state":  "open"
			"labels": [
				13509180042,
				13509180176,
				13509180275,
				13509180355,
			]
			"milestone": 20636067
			"pr":        false
		},
		{
			"number": 12
			"id":     7066134224
			"node":   "I_kwDOWWHq_c8AAAABpSym0A"
			"title":  "Pilot:Schema"
			"body":   "fadb1279e9138653001ec7262169d977875b109235af39ddc8539594c61770fa"
			"state":  "open"
			"labels": [
				13509180042,
				13509180219,
				13509180275,
				13509180355,
			]
			"milestone": 20636067
			"pr":        false
		},
		{
			"number": 13
			"id":     7066134477
			"node":   "I_kwDOWWHq_c8AAAABpSynzQ"
			"title":  "Pilot:Adapter"
			"body":   "a8ffc7a3adc40f5b45ff43cfe0a08fad9a76eb7bf5a54aa87d3d098f01fa0007"
			"state":  "open"
			"labels": [
				13509180042,
				13509180219,
				13509180275,
				13509180355,
			]
			"milestone": 20636067
			"pr":        false
		},
		{
			"number": 14
			"id":     7066134745
			"node":   "I_kwDOWWHq_c8AAAABpSyo2Q"
			"title":  "Pilot:Verification"
			"body":   "a76a8119f078890c02c572346b8351e903bcdcb4e5bf01685e8a5493d4e68a79"
			"state":  "open"
			"labels": [
				13509180042,
				13509180219,
				13509180275,
				13509180355,
			]
			"milestone": 20636067
			"pr":        false
		},
	]
	"labels": [
		{
			"id":   13509180042
			"node": "LA_kwDOWWHq_c8AAAADJTW6ig"
			"name": "pilot:governance"
		},
		{
			"id":   13509180104
			"node": "LA_kwDOWWHq_c8AAAADJTW6yA"
			"name": "kind:umbrella"
		},
		{
			"id":   13509180176
			"node": "LA_kwDOWWHq_c8AAAADJTW7EA"
			"name": "kind:proposal"
		},
		{
			"id":   13509180219
			"node": "LA_kwDOWWHq_c8AAAADJTW7Ow"
			"name": "kind:fragment"
		},
		{
			"id":   13509180275
			"node": "LA_kwDOWWHq_c8AAAADJTW7cw"
			"name": "origin:conversation"
		},
		{
			"id":   13509180355
			"node": "LA_kwDOWWHq_c8AAAADJTW7ww"
			"name": "profile:offline"
		},
	]
	"milestones": [
		{
			"id":     20636067
			"node":   "MI_kwDOWWHq_c4BOuGj"
			"number": 1
			"title":  "Pilot:Governance"
			"state":  "open"
			"members": [
				11,
				12,
				13,
				14,
			]
		}
	]
}
