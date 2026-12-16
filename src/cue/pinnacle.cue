package desktop

import pc "example.org/desktop/src/cue/platform/pinnacle"

plan: create: {
	"generated/desktop.json": contents: desired.pinnacle
	"generated/bindings.txt": {encoding: "text", contents: pc.Matrix(desired.pinnacle)}
	"generated/pinnacle.rs":  {encoding: "text", contents: pc.Rust}
}
