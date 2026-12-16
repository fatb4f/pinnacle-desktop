@experiment(functions)

package issues

// Public API. A trusted caller supplies intent and a fresh, normalized snapshot.
// The adapter executes only a validated plan whose blockers list is empty.
#Request: {
	desired!:  #Desired
	observed!: #Snapshot
}
#Action: or(trackerProtocol.actions)
#Plan: {
	key:      #IssueKey
	action:   #Action
	blockers: [...string]
	target?:  int & >0
	parent?:  int & >0
	write?: {
		title:        #Line
		managedBody:  string
		state:        "open" | "closed"
		addLabels:    [...string]
		removeLabels: [...string]
	}
}
#Lifecycle: func(req: #Request) -> #Plan
#Lifecycle: func(req: #Request) -> #Plan: _reconcile(req, #Project(req.desired))

#Project: func(d: #Desired) -> #Projection: _project(d)
#Input:   {request!: #Request}

// The caller supplies priority. Umbrellas are durable tracking containers.
#Umbrella: func(name: #Route, priorityValue: #TrackerPriority) -> #Desired: {
	let r = #Routes[name]
	route: name
	role:  "umbrella"
	title: r.title
	scope: r.scope
	issue: {
		apiVersion: #TrackerSchema
		kind:       "EngineeringWorkIssue"
		origin:     "engineering-intent"
		entity:     {kind: "project", id: r.id}
		work:       {class: "architecture", slug: "umbrella"}
		state:      "in-progress"
		priority:   priorityValue
		objective:  "Coordinate independently resolvable children in this scope."
		authority:  [{path: "admin/contracts/governance/issues-workflow/routing.cue", role: "semantic"}]
		acceptance: [{id: "open-parent", statement: "The umbrella stays open while children resolve independently.", state: "pending"}]
	}
}
