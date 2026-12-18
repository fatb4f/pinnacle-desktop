// Compiled alongside the CUE projection, with no compositor or session bus.
use controller_conformance::*;
use serde::{de::DeserializeOwned, Serialize};
use serde_json::{from_str, from_value, json, to_value, Value};
use std::num::NonZeroU64;
use zvariant::{serialized::Context, to_bytes, Endian, Type};

fn reference() -> Value {
    from_str(include_str!("../reference.json")).unwrap()
}

fn controller() -> Controller {
    Controller::new(NonZeroU64::new(7).unwrap())
}

#[test]
fn domain_and_serde() {
    let reference = reference();
    assert!(!LIVE_DISPATCH_ENABLED);
    for row in reference["mapping"].as_array().unwrap() {
        let request = json!({"action_id": row["id"]});
        let dto: DispatchRequest = from_value(request.clone()).unwrap();
        assert_eq!(to_value(dto.action_id.native()).unwrap(), row["native"]);
        assert_eq!(format!("{:?}", dto.action_id), row["direction"]);
        assert_eq!(to_value(dto).unwrap(), request);
    }

    for invalid in [
        json!(["focus_left"]),
        json!({"action_id":"quit"}),
        json!({"action_id":"output_left"}),
        json!({"action_id":"focus_left","authorized":true}),
        json!({"action_id":"focus_left","target":42}),
        json!({"action_id":"focus_left","owner":7}),
        json!({"action_id":{"focus_left":null}}),
    ] {
        assert!(from_value::<DispatchRequest>(invalid).is_err());
    }
    for input in reference["requests"].as_object().unwrap().values() {
        assert!(from_value::<DispatchRequest>(input.clone()).is_err());
    }
    for bad in ["0", "-1", "18446744073709551616", "1.0", "true", "\"1\""] {
        assert!(from_str::<Receipt>(&format!("{{\"ticket\":{bad}}}")).is_err());
    }
    let receipt = json!({"ticket":u64::MAX});
    assert!(from_value::<Receipt>(json!([5])).is_err());
    assert_eq!(
        to_value(from_value::<Receipt>(receipt.clone()).unwrap()).unwrap(),
        receipt
    );
    assert!(from_value::<Completion>(json!({
        "ticket":42, "action_id":"focus_left", "outcome":{"applied":null}
    }))
    .is_err());
    assert!(from_value::<Completion>(json!({
        "ticket":1, "action_id":"focus_left", "outcome":"queued"
    }))
    .is_err());
}

#[test]
fn admission() {
    let reference = reference();
    for (name, want) in reference["cases"].as_object().unwrap() {
        let obs: Observation = from_value(reference["requests"][name].clone()).unwrap();
        let decision = match controller().simulate_admission(&obs) {
            Ok(_) => json!("enqueue"),
            Err(reason) => json!(reason),
        };
        assert_eq!(&decision, want, "{name}");
    }
}

#[test]
fn tickets_survive_epoch_changes() {
    let reference = reference();
    let mut service = controller();
    for key in ["newOwner", "unverifiable"] {
        let obs = from_value(reference["execution"][key]["request"].clone()).unwrap();
        assert!(matches!(
            service.simulate_admission(&obs),
            Err(Rejection::Deny)
        ));
    }
    for (key, ticket) in [("confirmed", 1), ("newSession", 2)] {
        let obs = from_value(reference["execution"][key]["request"].clone()).unwrap();
        let accepted = service.simulate_admission(&obs).unwrap();
        assert_eq!(json!(accepted)["ticket"], ticket);
    }
}

#[test]
fn execution() {
    let reference = reference();
    let initial: Observation = from_value(reference["requests"]["focus_left"].clone()).unwrap();
    for (name, case) in reference["execution"].as_object().unwrap() {
        let accepted = controller().simulate_admission(&initial).unwrap();
        assert_eq!(json!(accepted), reference["accepted"]);
        let now: Observation = from_value(case["request"].clone()).unwrap();
        let mut attempts = 0;
        let (completion, phase) = accepted.complete(&now, |action, target| {
            assert_eq!(action, Native::FocusLeft);
            assert_eq!(target.get(), 42);
            attempts += 1;
            from_value(case["readback"].clone()).unwrap()
        });
        let expected = &case["result"];
        assert_eq!(json!(completion), expected["completion"], "{name}");
        let decoded: Completion = from_value(expected["completion"].clone()).unwrap();
        assert_eq!(json!(decoded), json!(completion));
        assert_eq!(json!(phase), expected["phase"], "{name}");
        assert_eq!(attempts, expected["attempts"], "{name}");
        assert_eq!(expected["replay"], false);
    }
}

// A zvariant struct groups the top-level arguments for a multi-field body.
fn body<T>(key: &str, signature: &str, value: T)
where
    T: Type + Serialize + DeserializeOwned + Eq + std::fmt::Debug,
{
    let python: Value = from_str(include_str!("../wire.json")).unwrap();
    let bytes: Vec<u8> = from_value(python[key].clone()).unwrap();
    assert_eq!(T::SIGNATURE.to_string(), signature, "{key}");
    let data = to_bytes(Context::new_dbus(Endian::Little, 0), &value).unwrap();
    assert_eq!(data.bytes(), bytes, "{key}");
    let (decoded, used): (T, _) = data.deserialize().unwrap();
    assert_eq!(used, bytes.len());
    assert_eq!(decoded, value);
}

#[test]
fn dbus_bodies_match_dbus_fast() {
    let rows: Vec<Binding> = from_str(include_str!("../bindings.json")).unwrap();
    body("bindings", "a(ssss)", rows);
    body(
        "status",
        "(tsssb)",
        Status {
            epoch: u64::MAX,
            phase: Phase::Ready,
            requested_layer: Layer::Navigate,
            confirmed_layer: Layer::Default,
            observation_fresh: true,
        },
    );
    let request = DispatchRequest {
        action_id: ActionId::Left,
    };
    let receipt = Receipt {
        ticket: Ticket(NonZeroU64::MAX),
    };
    body("dispatch", "s", request.action_id);
    body("ticket", "t", receipt.ticket);
    let event = Completion {
        ticket: receipt.ticket,
        action_id: request.action_id,
        outcome: Outcome::Applied,
    };
    body("completed", "(tss)", event);

    let context = Context::new_dbus(Endian::Little, 0);
    let zero = to_bytes(context, &0u64).unwrap();
    assert!(zero.deserialize::<Ticket>().is_err());
    let bad = to_bytes(context, "quit").unwrap();
    assert!(bad.deserialize::<ActionId>().is_err());
    let invalid = to_bytes(context, &(42u64, "focus_left", "queued")).unwrap();
    assert!(invalid.deserialize::<Completion>().is_err());
}
