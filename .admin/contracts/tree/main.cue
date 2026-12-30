// Validate a filesystem or Git index inventory with cue vet -c -d '#Tree'.
// Required labels test presence. Regular labels could synthesize missing files.
package tree

#Tree: #Checkout & {bin?: _|_, ...}

#Checkout: {
	// The installed prefix may contain the local Collector link.
	bin?: {"otelcol"!: "symlink"}
	".admin"!: {
		"worktrees.py"!: #File
		contracts!: {
			tree!: {
				"main.cue"!:     #File
				"layout.cue"!:   #File
				"check.py"!:     #File
				"test_tree.py"!: #File
				...
			}
			[string]: #Directory
		}
		...
	}
	".agents"!: {
		"AGENTS.md"!:      #File
		"plugins.json"?:   #File
		"agy-admin.cue"?:  #File
		"agy-admin.json"?: #File
	}
	".github"!:        {workflows!: {"tree.yml"!: #File, ...}, ...}
	".gitignore"!:     #File
	"AGENTS.md"!:      #File
	"README.md"!:      #File
	"pyproject.toml"!: #File
	"uv.lock"!:        #File
	"cue.mod"!: "module.cue"!: #File

	src!:       #Sources
	crates!:    #Crates
	generated!: #Generated
	scripts!: {
		"build.sh"!:             #File
		"descriptor.py"!:        #File
		"native-check.sh"!:      #File
		"verify-toolchains.sh"!: #File
		...
	}
	tests!: {
		"check_contract.py"!: #File
		fixtures!:            {"drift.json"!: #File, ...}
		...
	}
	docs!: {
		"INSTALL-PROMPT.md"!: #File
		SHA256SUMS!:          #File
		...
	}
}
