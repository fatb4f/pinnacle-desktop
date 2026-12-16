use opentelemetry::logs::{LogRecord, Logger};
#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Event { pub kind: Signal, pub window_id: u32 }
impl Event {
    pub fn emit(self, logger: &impl Logger) { self.kind.emit(logger,self.window_id); }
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
}

