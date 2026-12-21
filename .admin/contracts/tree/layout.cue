package tree

#File:      "file"
#Directory: {[string]: #File | #Directory}

// Keep implementation boundaries closed. Packages can grow independently.
#Sources: {
	cue!: {
		"app.cue"!: #File
		platform!: {
			"main.cue"!: #File
			pinnacle!:   #Directory
			...
		}
		...
	}
	pinnacle_desktop!: {
		"__init__.py"!:    #File
		"signals.py"!:     #File
		"listener.py"!:    #File
		"notify_demo.py"!: #File
		...
	}
	proto!: {LICENSE!: #File, pinnacle!: #Directory, ...}
}

#Crate: {
	"Cargo.toml"!: #File
	"Cargo.lock"!: #File
	src!:          {"lib.rs"!: #File, ...}
	...
}

#LibraryCrate: {
	"Cargo.toml"!: #File
	src!:          {"lib.rs"!: #File, ...}
	...
}

#BinCrate: {
	"Cargo.toml"!: #File
	"Cargo.lock"!: #File
	src!:          {"main.rs"!: #File, ...}
	...
}

#Crates: {
	"desktop-native"!:    #Crate & {"pyproject.toml"!: #File, ...}
	"signal-contract"!:   #Crate
	"pinnacle-api"!:      #LibraryCrate
	"pinnacle-api-defs"!: #LibraryCrate
	"pinnacle-config"!:   #BinCrate
}

#Generated: {
	"plan.json"!: #File
	"wire.json"!: #File
	"wire.pb"!:   #File
	pinnacle!:    #Directory
	...
}

// Only the worktree adapter skips these local directories. The Git index
// check always sees tracked files, even when a path matches .gitignore.
local: {
	links: ["bin/otelcol"]
	directories: [".git", ".venv", ".pytest_cache", ".ruff_cache",
		"crates/desktop-native/target", "crates/signal-contract/target",
		"crates/pinnacle-api/target", "crates/pinnacle-api-defs/target",
		"crates/pinnacle-config/target"]
	cacheNames: ["__pycache__"]
}
