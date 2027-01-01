use opentelemetry::logs::{LogRecord, Logger};
use opentelemetry::trace::{Span, Tracer};
use opentelemetry::KeyValue;
#[derive(Clone, Copy, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Event { pub kind: Signal, pub window_id: u32 }
impl Event {
    pub fn emit(self, logger: &impl Logger) { self.kind.emit(logger,self.window_id); }
    pub fn emit_span(self, tracer: &impl Tracer) { self.kind.emit_span(tracer,self.window_id); }
}
#[derive(Clone, Copy, serde::Deserialize)]
pub enum Signal { #[serde(rename = "window.focused")] WindowFocused, #[serde(rename = "window.created")] WindowCreated, #[serde(rename = "window.destroyed")] WindowDestroyed }
impl Signal {
    pub fn name(self) -> &'static str {
        match self {
            Self::WindowFocused => "window.focused",
            Self::WindowCreated => "window.created",
            Self::WindowDestroyed => "window.destroyed",
        }
    }
    pub fn emit(self, logger: &impl Logger, window_id: u32) {
        let mut record = logger.create_log_record();
        record.set_event_name(self.name());
        record.add_attribute("window.id", i64::from(window_id));
        logger.emit(record);
    }
    pub fn emit_span(self, tracer: &impl Tracer, window_id: u32) {
        let mut span = tracer.start(self.name());
        span.set_attribute(KeyValue::new("window.id", i64::from(window_id)));
        span.end();
    }
}

