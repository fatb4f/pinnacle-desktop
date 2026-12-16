@experiment(functions)

package architecture

import (
	"list"
	"strings"
)

// A Rust enum normally encodes its ordinal. Convert through a checked string
// for both Serde and D-Bus so an unknown wire ID cannot become a variant.
_wireEnum: func(name: string, rows: [...{variant: string, wire: string}]) -> string: """
	#[derive(Debug, PartialEq, Eq, Copy, Clone, Serialize, Deserialize, zvariant::Type)]
	#[serde(into = "String", try_from = "String")]
	#[zvariant(signature = "s")]
	pub enum \(name) { \(strings.Join([for row in rows {row.variant}], ", ")) }

	impl \(name) {
	    pub fn parse(value: &str) -> Option<Self> {
	        match value {
	\(strings.Join([for row in rows {"            \"\(row.wire)\" => Some(Self::\(row.variant)),"}], "\n"))
	            _ => None,
	        }
	    }
	}

	impl TryFrom<String> for \(name) {
	    type Error = &'static str;
	    fn try_from(value: String) -> Result<Self, Self::Error> {
	        Self::parse(&value).ok_or("unknown \(name)")
	    }
	}

	impl From<\(name)> for String {
	    fn from(value: \(name)) -> Self {
	        match value {
	\(strings.Join([for row in rows {"            \(name)::\(row.variant) => \"\(row.wire)\".to_owned(),"}], "\n"))
	        }
	    }
	}
	"""

// Only the synthetic entry point can issue a ticket. The test adapter supplies
// observations and a single-use stand-in for the native call and readback.
artifacts: "domain.rs": {
	let focus = architecture.projections.focus
	let phases = list.SortStrings([for name, _ in architecture.control.transitions {name}])
	let layers = list.SortStrings([for name, _ in architecture.pinnacle.preview.layers {name}])
	let invalid = {
		authorized:   "!self.authorized"
		ready:        "!matches!(self.phase, Phase::Ready)"
		unlocked:     "!matches!(self.lock, Lock::Unlocked)"
		fresh:        "!self.fresh"
		currentEpoch: "self.epoch != self.observed_epoch"
		allowed:      "action.is_none()"
		eligible:     "!self.eligible"
		sameOutput:   "!self.same_output"
		capacity:     "admission && self.queue_full"
	}
	let rules = [for g in architecture.control.admission.rules {
		"        if \(invalid[g.check]) { return Err(Rejection::\(strings.ToTitle(g.onFailure))); }"
	}]
	"""
		use serde::{Deserialize, Serialize};

		pub const LIVE_DISPATCH_ENABLED: bool = \(architecture.control.liveDispatchEnabled);

		\(_wireEnum("ActionId", [for row in focus {{variant: row.direction, wire: row.id}}]))

		\(_wireEnum("Phase", [for p in phases {{variant: strings.ToTitle(p), wire: p}}]))

		\(_wireEnum("Layer", [for l in layers {{variant: strings.ToTitle(l), wire: l}}]))

		\(_wireEnum("Outcome", [for o in architecture.control.outcomes {{variant: strings.ToTitle(o), wire: o}}]))

		#[derive(Debug, PartialEq, Eq, Serialize)]
		pub enum Native { \(strings.Join([for row in focus {row.native}], ", ")) }

		impl ActionId {
		    pub fn native(self) -> Native {
		        match self {
		\(strings.Join([for row in focus {"            Self::\(row.direction) => Native::\(row.native),"}], "\n"))
		        }
		    }
		}

		// Serde structs normally also accept positional JSON arrays. Only
		// binary D-Bus bodies may omit the field names on these records.
		macro_rules! record {
		    ($name:ident { $($field:ident: $ty:ty),+ }) => {
		        #[derive(Debug, PartialEq, Eq, Serialize, zvariant::Type)]
		        pub struct $name { $(pub $field: $ty),+ }

		        impl<'de> Deserialize<'de> for $name {
		            fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
		                #[derive(Deserialize)]
		                #[serde(deny_unknown_fields)]
		                struct Fields { $($field: $ty),+ }
		                struct Named;
		                impl<'a> serde::de::Visitor<'a> for Named {
		                    type Value = Fields;
		                    fn expecting(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
		                        f.write_str("an object with named fields")
		                    }
		                    fn visit_map<M: serde::de::MapAccess<'a>>(self, map: M) -> Result<Fields, M::Error> {
		                        Fields::deserialize(serde::de::value::MapAccessDeserializer::new(map))
		                    }
		                }
		                let fields = if d.is_human_readable() { d.deserialize_map(Named)? }
		                             else { Fields::deserialize(d)? };
		                Ok(Self { $($field: fields.$field),+ })
		            }
		        }
		    };
		}
		record!(DispatchRequest { action_id: ActionId });
		record!(Receipt { ticket: u64 });
		record!(Completion { ticket: u64, action_id: ActionId, outcome: Outcome });
		record!(Status { epoch: u64, phase: Phase, requested_layer: Layer,
		                 confirmed_layer: Layer, observation_fresh: bool });

		#[derive(Debug, PartialEq, Eq, Serialize, Deserialize, zvariant::Type)]
		#[serde(deny_unknown_fields)]
		pub struct Binding { pub id: String, pub layer: Layer, pub group: String, pub description: String }

		#[derive(Debug, Deserialize)]
		#[serde(rename_all = "lowercase")]
		pub enum Lock { Locked, Unlocked, Unknown }

		#[derive(Debug, Deserialize)]
		#[serde(rename_all = "lowercase")]
		pub enum Readback { Confirmed, Failed, Mismatch, Unknown }

		#[derive(Debug, Serialize)]
		#[serde(rename_all = "lowercase")]
		pub enum Rejection { Deny, Noop, Busy }

		#[derive(Deserialize)]
		#[serde(deny_unknown_fields, rename_all = "camelCase")]
		pub struct Observation {
		    action: String, phase: Phase, lock: Lock, epoch: u64, observed_epoch: u64,
		    authorized: bool, fresh: bool, same_output: bool, eligible: bool, queue_full: bool,
		}

		impl Observation {
		    fn check(&self, admission: bool) -> Result<ActionId, Rejection> {
		        let action = ActionId::parse(&self.action);
		\(strings.Join(rules, "\n"))
		        action.ok_or(Rejection::Deny)
		    }

		    pub fn simulate_admission(&self, ticket: u64) -> Result<Accepted, Rejection> {
		        Ok(Accepted { ticket, action_id: self.check(true)?, epoch: self.epoch })
		    }
		}

		// Keep the accepted action and epoch private. Consume the ticket exactly once.
		#[derive(Debug, Serialize)]
		pub struct Accepted { ticket: u64, action_id: ActionId, epoch: u64 }

		impl Accepted {
		    pub fn complete(self, now: &Observation, attempt: impl FnOnce(Native) -> Readback)
		        -> (Completion, Phase)
		    {
		        let Self { ticket, action_id, epoch } = self;
		        let mut phase = now.phase;
		        let outcome = if epoch != now.epoch || Some(action_id) != ActionId::parse(&now.action) {
		            Outcome::Denied
		        } else {
		            match now.check(false) {
		                Err(Rejection::Noop) => Outcome::Noop,
		                Err(_) => Outcome::Denied,
		                Ok(action) => match attempt(action.native()) {
		                    Readback::Confirmed => Outcome::Applied,
		                    Readback::Failed => Outcome::Failed,
		                    Readback::Mismatch | Readback::Unknown => {
		                        phase = Phase::\(strings.ToTitle(architecture.control.transitions.ready.uncertain));
		                        Outcome::Uncertain
		                    }
		                }
		            }
		        };
		        (Completion { ticket, action_id, outcome }, phase)
		    }
		}

		"""
}
