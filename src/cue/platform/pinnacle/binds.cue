package pinnacle

#ExecArgv: {
	kind:  "app2unit" | "wezterm-tui"
	slice: =~"^[a-z][a-z0-9_-]{0,15}$"
	argv: [string, ...string]
}

#ExecHome: {
	kind:         "app2unit" | "wezterm-tui"
	slice:        =~"^[a-z][a-z0-9_-]{0,15}$"
	homeRelative: string & !=""
	args: [...string]
}

#Exec: #ExecArgv | #ExecHome

#Actions: {
	Terminal:      {group: "Apps", capability: "terminal", description: "Open WezTerm"}
	Passage:       {group: "Apps", capability: "credentials", description: "Pick a password from Passage", exec: #Exec}
	WifiMenu:      {group: "Apps", capability: "connectivity", description: "Wi-Fi quick menu", exec: #Exec}
	WifiTui:       {group: "Apps", capability: "connectivity", description: "Wi-Fi TUI (impala)", exec: #Exec}
	BluetoothMenu: {group: "Apps", capability: "connectivity", description: "Bluetooth quick menu", exec: #Exec}
	BluetoothTui:  {group: "Apps", capability: "connectivity", description: "Bluetooth TUI (bluetui)", exec: #Exec}
	AudioMenu:     {group: "Apps", capability: "connectivity", description: "Audio quick menu", exec: #Exec}
	AudioTui:      {group: "Apps", capability: "connectivity", description: "Audio mixer TUI (wiremix)", exec: #Exec}
	VpnTui:        {group: "Apps", capability: "connectivity", description: "WireGuard VPN TUI", exec: #Exec}
	Close:         {group: "Window", capability: "windows", description: "Close focused window"}
	Float:         {group: "Window", capability: "windows", description: "Toggle floating"}
	Maximize:      {group: "Window", capability: "windows", description: "Toggle maximized"}
	Fullscreen:    {group: "Window", capability: "windows", description: "Toggle fullscreen"}
	MoveGrab:      {group: "Window", capability: "windows", description: "Drag window"}
	ResizeGrab:    {group: "Window", capability: "windows", description: "Resize window"}
	FocusInternal: {group: "Output", capability: "outputs", description: "Focus internal display"}
	FocusExternal: {group: "Output", capability: "outputs", description: "Focus external display"}
	MoveInternal:      {group: "Output", capability: "outputs", description: "Send pane or window to internal display"}
	MoveExternal:      {group: "Output", capability: "outputs", description: "Send pane or window to external display"}
	WindowSwitcher:    {group: "Focus", capability: "windows", description: "Fuzzy-select any window across tags and outputs"}
	TagTerminal:       {group: "Focus", capability: "windows", description: "Switch to terminal tag"}
	TagBrowser:        {group: "Focus", capability: "windows", description: "Switch to browser tag"}
	ToggleTagTerminal: {group: "Focus", capability: "windows", description: "Toggle terminal tag"}
	ToggleTagBrowser:  {group: "Focus", capability: "windows", description: "Toggle browser tag"}
	MoveToTagTerminal: {group: "Window", capability: "windows", description: "Move focused window to terminal tag"}
	MoveToTagBrowser:  {group: "Window", capability: "windows", description: "Move focused window to browser tag"}
	TagPrevious:       {group: "Focus", capability: "windows", description: "Switch to previous tag"}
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
