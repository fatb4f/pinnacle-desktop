use crate::{Event, Signal};

#[derive(Debug, Eq, PartialEq)]
pub enum DecodeError {
    IntegerOutOfRange,
    Other,
}

/// Decode the generated event without emitting it. Only classify a range
/// rejection when widening just the integer admits the entire input.
pub fn decode_signal(bytes: &[u8]) -> Result<Event, DecodeError> {
    #[derive(serde::Deserialize)]
    #[serde(deny_unknown_fields)]
    struct WideEvent {
        #[serde(rename = "kind")]
        _kind: Signal,
        window_id: i128,
    }

    serde_json::from_slice::<Event>(bytes).map_err(|error| {
        if error.is_data()
            && serde_json::from_slice::<WideEvent>(bytes)
                .is_ok_and(|event| u32::try_from(event.window_id).is_err())
        {
            DecodeError::IntegerOutOfRange
        } else {
            DecodeError::Other
        }
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn typed_boundary() {
        let input = br#"{"kind":"window.focused","window_id":4294967295}"#;
        let event = decode_signal(input).unwrap();
        assert_eq!(event.kind.name(), "window.focused");
        assert_eq!(event.window_id, u32::MAX);

        for n in [-1, i64::from(u32::MAX) + 1] {
            let data = format!(r#"{{"kind":"window.focused","window_id":{n}}}"#);
            assert_eq!(
                decode_signal(data.as_bytes()).err(),
                Some(DecodeError::IntegerOutOfRange)
            );
        }
    }

    #[test]
    fn other_faults_do_not_prove_range() {
        for input in [
            r#"{"kind":"window.focused","window_id":"4294967296"}"#,
            r#"{"kind":"window.focused","window_id":4294967296.0}"#,
            r#"{"kind":"window.focused","window_id":4294967296,"extra":true}"#,
            r#"{"kind":"window.focused","window_id":4294967296,"window_id":7}"#,
            r#"{"kind":"unknown","window_id":4294967296}"#,
            r#"{"window_id":4294967296}"#,
            r#"{"kind":"window.focused","window_id":4294967296"#,
            r#"{"kind":"window.focused","window_id":4294967296}{}"#,
        ] {
            assert_eq!(
                decode_signal(input.as_bytes()).err(),
                Some(DecodeError::Other)
            );
        }
    }
}
