//! Rust reader for the binding and telemetry sections of a CUE-validated
//! desktop.json. The release-specific registration bridge lives in register.rs.
use serde::{de::Error, Deserialize, Deserializer};
use std::sync::mpsc::{sync_channel, Receiver, SyncSender};

include!("../../../generated/pinnacle.rs");

impl<'de> Deserialize<'de> for Action {
    fn deserialize<D: Deserializer<'de>>(de: D) -> Result<Self, D::Error> {
        String::deserialize(de)?.parse().map_err(D::Error::custom)
    }
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Binding {
    pub layer: String,
    pub mods: String,
    pub key: String,
    pub action: Action,
    pub target: Option<String>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Bindings {
    pub groups: Vec<String>,
    pub layers: Vec<String>,
    pub keys: Vec<Binding>,
}

#[derive(Debug, Deserialize)]
struct Telemetry {
    capacity: usize,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Profile {
    schema_version: u32,
    version: String,
    rust_api: String,
    pub binds: Bindings,
    telemetry: Telemetry,
}

impl Profile {
    /// Read a validated projection at runtime. The caller must run the CUE
    /// checks first. This reader consumes only the sections the adapter needs.
    pub fn read(bytes: &[u8]) -> Result<Self, serde_json::Error> {
        let profile: Self = serde_json::from_slice(bytes)?;
        if profile.schema_version != 1 || profile.version != "0.2.4" || profile.rust_api != "0.2.0"
        {
            return Err(Error::custom("unsupported Pinnacle contract version"));
        }
        if !(1..=1024).contains(&profile.telemetry.capacity) {
            return Err(Error::custom("invalid telemetry queue capacity"));
        }
        Ok(profile)
    }

    pub fn action_queue(&self) -> (ActionSender, Receiver<Action>) {
        let (tx, rx) = sync_channel(self.telemetry.capacity);
        (ActionSender(tx), rx)
    }
}

/// Callbacks have no exporter, retry, blocking send or payload other than
/// the action ID. The optional consumer runs outside the callback.
#[derive(Clone)]
pub struct ActionSender(SyncSender<Action>);

impl ActionSender {
    pub fn record(&self, action: Action) -> bool {
        self.0.try_send(action).is_ok()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{json, Value};

    const DESKTOP: &[u8] = include_bytes!("../../../generated/desktop.json");

    #[test]
    fn metadata_matches_profile_and_accepts_data_only_rebinding() {
        let mut data: Value = serde_json::from_slice(DESKTOP).unwrap();
        for (name, spec) in data["actions"].as_object().unwrap() {
            let (group, desc) = name.parse::<Action>().unwrap().metadata();
            assert_eq!(group, spec["group"]);
            assert_eq!(desc, spec["description"]);
        }
        data["binds"]["keys"][0]["key"] = json!("t");
        let p = Profile::read(&serde_json::to_vec(&data).unwrap()).unwrap();
        assert_eq!(p.binds.keys[0].key, "t");
        assert_eq!(p.binds.keys[0].action, Action::Terminal);
    }

    #[test]
    fn bad_versions_actions_and_unbounded_capacity_fail() {
        for (path, bad) in [
            ("/schemaVersion", json!(2)),
            ("/version", json!("0.2.0")),
            ("/rustApi", json!("0.2.4")),
            ("/binds/keys/0/action", json!("Unknown")),
            ("/telemetry/capacity", json!(0)),
            ("/telemetry/capacity", json!(1025)),
        ] {
            let mut data: Value = serde_json::from_slice(DESKTOP).unwrap();
            *data.pointer_mut(path).unwrap() = bad;
            assert!(Profile::read(&serde_json::to_vec(&data).unwrap()).is_err());
        }
    }

    #[test]
    fn stalled_and_disconnected_consumers_drop_events() {
        let p = Profile::read(DESKTOP).unwrap();
        let (tx, rx) = p.action_queue();
        for _ in 0..p.telemetry.capacity {
            assert!(tx.record(Action::Overview));
        }
        assert!(!tx.record(Action::Close));
        assert_eq!(rx.try_recv(), Ok(Action::Overview));
        assert!(tx.record(Action::Launcher));
        drop(rx);
        assert!(!tx.record(Action::Maximize));
    }
}
