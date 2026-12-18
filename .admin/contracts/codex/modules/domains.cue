package modules

_workers: ["remote-cloud", "remote-host", "locale-host", "desktop-app-host", "desktop-app-cloud"]

workers: [for w in _workers {
	id:      w
	android: w == "remote-cloud" || w == "remote-host"
	cloud:   w == "remote-cloud" || w == "desktop-app-cloud"
}]

// Android controls a remote worker. It is never a sixth execution domain.
#Route: {
	client!:     "desktop" | "cloud" | "cli" | "sdk"
	controller!: "direct" | "android"
	worker!:     or(_workers)
	if controller == "android" {worker!: or([for w in workers if w.android {w.id}])}
}
