@experiment(functions)
package platform

#State:    "healthy" | "failed" | "unknown"
#Decision: "observe" | "review" | "hold"
#Rule:     func(state: #State) -> #Decision
Decide: #Rule & (func(state: #State) -> #Decision: {
	let actions = {healthy: "hold", failed: "review", unknown: "observe"}
	actions[state]
})
#Observation: {
	state: *"unknown" | #State
	if state != "unknown" {evidence!: string & !=""}
}
