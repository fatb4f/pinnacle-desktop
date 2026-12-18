package pinnacle

#Actions: {
	Terminal:     {group: "Apps", capability: "terminal", description: "Open WezTerm"}
	Launcher:     {group: "Apps", capability: "launcher", description: "Launch an application"}
	Overview:     {group: "Apps", capability: "overview", description: "Pick a visible window"}
	Close:        {group: "Window", capability: "windows", description: "Close focused window"}
	Float:        {group: "Window", capability: "windows", description: "Toggle floating"}
	Maximize:     {group: "Window", capability: "windows", description: "Toggle maximized"}
	Fullscreen:   {group: "Window", capability: "windows", description: "Toggle fullscreen"}
	MoveGrab:     {group: "Window", capability: "windows", description: "Drag window"}
	ResizeGrab:   {group: "Window", capability: "windows", description: "Resize window"}
	MoveInternal: {group: "Output", capability: "outputs", description: "Move and follow to internal display"}
	MoveExternal: {group: "Output", capability: "outputs", description: "Move and follow to external display"}
	MonitorLeft:  {group: "Output", capability: "outputs", description: "Focus monitor to the left"}
	MonitorRight: {group: "Output", capability: "outputs", description: "Focus monitor to the right"}
	CycleNext:    {group: "Focus", capability: "windows", description: "Fullscreen next window on monitor"}
	CyclePrev:    {group: "Focus", capability: "windows", description: "Fullscreen previous window on monitor"}
	for dir in ["Left", "Right", "Up", "Down"] {
		"Focus\(dir)": {group: "Focus", capability: "windows", description: "Focus \(dir)"}
	}
	BrightnessUp:   {group: "Hardware", capability: "osd", description: "Increase brightness", command: "brightness-up"}
	BrightnessDown: {group: "Hardware", capability: "osd", description: "Decrease brightness", command: "brightness-down"}
	VolumeUp:       {group: "Hardware", capability: "osd", description: "Increase volume", command: "volume-up"}
	VolumeDown:     {group: "Hardware", capability: "osd", description: "Decrease volume", command: "volume-down"}
	Mute:           {group: "Hardware", capability: "osd", description: "Toggle mute", command: "volume-toggle"}
	EnterLayer:     {group: "Layer", capability: "layers", description: "Enter bind layer"}
	ExitLayer:      {group: "Layer", capability: "layers", description: "Return to default"}
	Reload:         {group: "Session", capability: "config", description: "Reload configuration"}
	Quit:           {group: "Session", capability: "config", description: "Quit Pinnacle"}
}
#Binds: {
	groups: ["Apps", "Window", "Focus", "Output", "Hardware", "Layer", "Session"]
	layers: ["default", ...#LayerName]
	keys:   [#Binding, ...#Binding]
}
