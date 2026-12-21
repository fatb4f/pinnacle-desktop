@experiment(functions)

package pinnacle

import (
	"strings"
	"strconv"
)

// Emit the action vocabulary independently of the user's selected chords.
Rust: """
	// Generated from src/cue/platform/pinnacle/binds.cue.
	#[derive(Clone, Copy, Debug, PartialEq, Eq)]
	pub enum Action {
	    \(strings.Join([for id, _ in #Actions {"\(id),"}], "\n    "))
	}

	impl Action {
	    pub fn metadata(self) -> (&'static str, &'static str) {
	        match self {
	            \(strings.Join([for id, a in #Actions {
		"Self::\(id) => (\(strconv.Quote(a.group)), \(strconv.Quote(a.description))),"
	}], "\n            "))
	        }
	    }
	}

	impl std::str::FromStr for Action {
	    type Err = &'static str;

	    fn from_str(name: &str) -> Result<Self, Self::Err> {
	        match name {
	            \(strings.Join([for id, _ in #Actions {"\"\(id)\" => Ok(Self::\(id)),"}], "\n            "))
	            _ => Err("unknown Pinnacle action"),
	        }
	    }
	}
	"""

_pad: func(s: string, width: int) -> string: s + strings.Repeat(" ", width-len(s))
Matrix: func(pc: #Contract) -> string: {
	let names = {mod: "Super+", "mod+shift": "Super+Shift+", "mod+ctrl": "Super+Ctrl+", shift: "Shift+", none: ""}
	let rows = [for b in pc.binds.keys {
		let a = pc.actions[b.action]
		let keyName = *{btn_left: "Mouse1", btn_right: "Mouse3", space: "Space"}[b.key] | b.key
		let chord = names[b.mods] + keyName
		let label = *(" " + b.target) | ""
		"\(_pad(b.layer, 16)) | \(_pad(chord, 24)) | \(_pad(a.group, 8)) | \(a.description)\(label)"
	}]
	let result = """
		Layer            | Key or button            | Group    | Action
		-----------------+--------------------------+----------+-------------------------------------
		\(strings.Join(rows, "\n"))

		In a nested window use Alt in place of Super.

		"""
	result
}
