pub mod pinnacle;
mod decoder;
pub use decoder::{decode_signal, DecodeError};
include!("../../../generated/events.rs");
#[test]
fn names(){
 assert_eq!(Signal::WindowFocused.name(),"window.focused");
 assert_eq!(Signal::WindowCreated.name(),"window.created");
 assert_eq!(Signal::WindowDestroyed.name(),"window.destroyed");
}
#[test]
fn emit_span_noop(){
 use opentelemetry::trace::TracerProvider;
 let tracer = opentelemetry::trace::noop::NoopTracerProvider::new().tracer("desktop.pinnacle");
 Event { kind: Signal::WindowFocused, window_id: 42 }.emit_span(&tracer);
}
#[test]
fn parity(){
 let corpus: Vec<(serde_json::Value,bool)>=serde_json::from_str(include_str!("../../../generated/corpus.json")).unwrap();
 assert_eq!(corpus.len(),11);
 for (v,ok) in corpus {
    let event=serde_json::from_value::<Event>(v.clone());
    assert_eq!(event.is_ok(),ok,"{}",v);
    if let Ok(e)=event {assert_eq!(e.kind.name(),v["kind"].as_str().unwrap());}
 }
}
