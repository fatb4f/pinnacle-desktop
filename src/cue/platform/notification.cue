package platform

// Only numeric metadata and a lifecycle verb may cross the Python/Rust boundary.
#Notification: close({
	id:    uint32 & >0
	kind:  "received" | "replaced" | "closed"
	value: int
	if kind == "closed" {value: >=1 & <=4}
	if kind != "closed" {value: >=0 & <=2}
})
