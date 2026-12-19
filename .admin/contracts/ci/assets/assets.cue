// Inputs for the offline asset lane. The desktop ABI remains at v0.2.4.
package assets

import "strings"

#SHA256:   string & =~"^[0-9a-f]{64}$"
#Revision: string & =~"^[0-9a-f]{40}$"
#Archive: {
	url!:    string & =~"^https://(github.com|codeload.github.com)/"
	sha256!: #SHA256
}
#Binary: {
	archive!: #Archive
	member!:  string
	sha256!:  #SHA256
}
#Plan: {
	platform:   "linux-amd64"
	compiler!:  #Binary
	collector!: #Binary
	python!:    {version!: string, archive!: #Archive}
	edge!: {
		revision!: #Revision
		archive!:  #Archive
		go!:       string
		sum!:      #SHA256
		sha256!:   #SHA256
	}
	pinnacle!: {
		revision!: #Revision
		archive!:  #Archive
		lock!:     #SHA256
		version!:  string
		rust!:     string
	}
}
assets: #Plan & {
	compiler: {
		archive: {
			url:    "https://github.com/cue-lang/cue/releases/download/v0.18.0/cue_v0.18.0_linux_amd64.tar.gz"
			sha256: "6f763cc20c42174344fbead70737714d63a50c3fa7ec71179e67974c4f9c5f81"
		}
		member: "cue"
		sha256: "602b58e9e6573f5b0523dd7584027341ce70c6d397b75cb8b50913f4c008e296"
	}
	// Latest stable CPython at the review date. Refresh the release and
	// digest together so a replay never resolves a moving version.
	python: {
		version: "3.15.3"
		archive: {
			url:    "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.15.3%2B20261215-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"
			sha256: "8b24d2ebd7326059c68fabc9101526523421fc54b3a56e89e77b113111677da5"
		}
	}
	collector: {
		archive: {
			url:    "https://github.com/open-telemetry/opentelemetry-collector-releases/releases/download/v0.153.0/otelcol-contrib_0.153.0_linux_amd64.tar.gz"
			sha256: "f7be4acf2c04058875073afc2e74ef885a66ef4fac8a4bfc93faa7235cb1c174"
		}
		member: "otelcol-contrib"
		sha256: "94ba79a176cb816ea19683f6d30452e6ab805bfb87fa28e52ba320f26ef7e1d4"
	}
	edge: {
		revision: "8617a06d5b458f502f741ea9a7d8afd1f91e7a3e"
		archive: {
			url:    "https://codeload.github.com/cue-lang/cue/tar.gz/\(revision)"
			sha256: "d81cf3f28c5705db0e32534bfbc2a3203879556c71465646c8e8bbe34fcfd912"
		}
		go:     "1.27.4"
		sum:    "435c0d91146a1eb6f5fabe963b4a910c8a4597d3f703bc935aab03ea73e07e2e"
		sha256: "714ba4ac4440783543938eb69d7f1bc0b14d2a2c190f8f9f72400cc5351e9526"
	}
	pinnacle: {
		revision: "c41cae17df9f2d7acb3f51d6309952ad45687cd1"
		archive: {
			url:    "https://codeload.github.com/pinnacle-comp/pinnacle/tar.gz/\(revision)"
			sha256: "28f1ef9739c50d498afebd5ca08dd1e438fbd550920e9f0373d5711157d60f50"
		}
		lock:    "ec23b4305d7ba628cc73d0fcd99734fc1cd908f2284d2dc79f87a4540e1faf15"
		version: "0.2.4"
		rust:    "1.94.0"
	}
}

// Build inputs and the nested executable use disjoint stores. A verified
// restore can supply a runtime test input, never a compilation observation.
#RunnerAssets: {
	runner:   "ubuntu-24.04"
	platform: assets.platform
	cache: {
		for name, pin in {
			stable:    assets.compiler.archive
			python:    assets.python.archive
			collector: assets.collector.archive
			edge:      assets.edge.archive
			pinnacle:  assets.pinnacle.archive
		} {
			(name): {
				action: "fetch"
				url:    pin.url
				sha256: pin.sha256
			}
		}
		edgeBinary: {
			action: "go-build"
			source: "edge"
			go:     assets.edge.go
			goSum:  assets.edge.sum
			sha256: assets.edge.sha256
		}
	}
	replay: {
		"cue":                 assets.compiler.sha256
		"cue-edge":            assets.edge.sha256
		"python.tar.gz":       assets.python.archive.sha256
		"otelcol-contrib":     assets.collector.sha256
		"pinnacle/Cargo.lock": assets.pinnacle.lock
	}
	save: {
		event:         "push"
		onMissOnly:    true
		offlineReplay: true
	}
	freshBuild: pinnacle: {
		source:          "pinnacle"
		version:         assets.pinnacle.version
		rust:            assets.pinnacle.rust
		cargoLock:       assets.pinnacle.lock
		fetch:           "locked"
		build:           "frozen"
		defaultFeatures: false
		events:          ["push", "workflow_dispatch"]
		revision:        assets.pinnacle.revision
		sourceSHA256:    assets.pinnacle.archive.sha256
		target:          "x86_64-unknown-linux-gnu"
		profile:         "dev"
		debug:           0
		restoreTarget:   false
		requireFresh:    true
	}
	nestedCache: {
		namespace:      "pinnacle-nested-v1"
		payload:        ["pinnacle"]
		profile:        "nested"
		saveEvent:      "push"
		expectedPin:    "external"
		key:            ["recipeSHA256", "executableSHA256"]
		exactHitOnly:   true
		onMiss:         "hold"
		qualifiesBuild: false
	}
	observations: {
		authority:             "#Bind/#Evaluate"
		freshPerRunAndAttempt: true
		cache:                 false
	}
	qualificationEvidence: false
}

runnerAssets: #RunnerAssets

// A diagnostic for this restore only. The independent observer still owes
// every check in the current CI plan. No spans or prior approvals are inputs.
#NestedInput: {
	kind!:             "nested-input"
	profile!:          runnerAssets.nestedCache.profile
	recipeSHA256!:     #SHA256 & !~"^0+$"
	executableSHA256!: #SHA256 & !~"^0+$"
	run!:              int & >0
	attempt!:          int & >0
	evidence!:         "pending"
	decision!:         "hold"
	compiledThisStep!: false
}

// Downloadable inputs for a dedicated Linux tool environment. The digest
// of the entire GitHub artifact must be supplied independently by consumers.
#HostBundle: {
	kind!:     "host-tools-v1"
	platform!: assets.platform
	revision!: #Revision & !~"^0+$"
	run!:      int & >0
	attempt!:  int & >0
	pin!:      string & =~"^[0-9a-f]{64}-[0-9a-f]{64}$"
	files!: {
		cue!:             assets.compiler.sha256
		"cue-edge"!:      assets.edge.sha256
		"python.tar.gz"!: assets.python.archive.sha256
		pinnacle!:        #SHA256 & !~"^0+$" & strings.Split(pin, "-")[1]
	}
	qualificationEvidence!: false
}

// The paired decoder uses a different CUE snapshot from the Host bundle.
// The conformance package owns _native (source and binary hashes, probe
// lock, target and exclusions). Check its tool requirements before reuse.
decoderAssets: {
	platform:        assets.platform
	python:          assets.python
	collectorSHA256: assets.collector.sha256
	cue: {
		go:         "1.27.5"
		experiment: "nodwarf5"
		goSum:      "435c0d91146a1eb6f5fabe963b4a910c8a4597d3f703bc935aab03ea73e07e2e"
	}
	rust:   "1.95.0"
	inputs: ["cue-source", "cue-binary", "locked-crate-archives"]
	validator: {
		compile: ["check.py", "native.py"]
		sources: [
			"cue.mod/module.cue",
			"src/cue/*.cue",
			".admin/contracts/conformance/*.cue",
			".admin/contracts/template/main.cue",
			".admin/contracts/template/modules/*.cue",
			".admin/contracts/template/scripts/project.py",
			".admin/contracts/implementation/check_issues.py",
			".admin/contracts/implementation/conformance/*.cue",
			".admin/contracts/implementation/schema/*.cue",
		]
	}
	cache: {
		namespace:             "pinnacle-decoder-v1"
		payload:               ["decoder_probe", "validator.zip"]
		key:                   ["recipeSHA256", "decoderSHA256", "validatorSHA256"]
		expectedPin:           "external"
		exactHitOnly:          true
		saveEvent:             "push"
		qualificationEvidence: false
	}
}
