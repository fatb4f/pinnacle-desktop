//! One isolated decoder observation. The caller owns the private Collector,
//! the input, and the expected outcome. No verdict is computed here.
use std::io::{self, Read};
use std::sync::{
    atomic::{AtomicI64, Ordering},
    Arc,
};
use std::time::Duration;

use opentelemetry::{
    logs::{LogRecord, Logger, LoggerProvider},
    InstrumentationScope,
};
use opentelemetry_otlp::{LogExporter, WithExportConfig};
use opentelemetry_sdk::{
    error::OTelSdkResult,
    logs::{LogProcessor, SdkLogRecord, SdkLoggerProvider},
    Resource,
};
use signal_contract::{decode_signal, DecodeError, Event, Signal};

const DISPATCH_SCOPE: &str = "desktop.pinnacle";

// Count synchronously, before batch export. A missing OTLP record alone
// cannot establish zero dispatches.
#[derive(Clone, Debug, Default)]
struct DispatchCount(Arc<AtomicI64>);

impl LogProcessor for DispatchCount {
    fn emit(&self, _: &mut SdkLogRecord, scope: &InstrumentationScope) {
        if scope.name() == DISPATCH_SCOPE {
            self.0.fetch_add(1, Ordering::SeqCst);
        }
    }

    fn force_flush(&self) -> OTelSdkResult {
        Ok(())
    }
}

impl DispatchCount {
    fn read(&self) -> i64 {
        self.0.load(Ordering::SeqCst)
    }

    fn calibrate(&self, logger: &impl Logger, window_id: u32) -> Result<(), &'static str> {
        let start = self.read();
        Event {
            kind: Signal::WindowFocused,
            window_id,
        }
        .emit(logger);
        if self.read() != start + 1 {
            return Err("dispatch counter calibration failed");
        }
        Ok(())
    }

    fn measure<T>(
        &self,
        logger: &impl Logger,
        operation: impl FnOnce() -> T,
    ) -> Result<(T, i64, i64), &'static str> {
        self.calibrate(logger, 1)?;
        let before = self.read();
        let outcome = operation();
        let after = self.read();
        self.calibrate(logger, 2)?;
        Ok((outcome, before, after))
    }
}

// Only the synthetic focus shape can enter telemetry. Leave the raw integer
// bytes untouched for the real decoder, including out-of-domain values.
fn allowed(input: &str) -> bool {
    input
        .strip_prefix(r#"{"kind":"window.focused","window_id":"#)
        .and_then(|s| s.strip_suffix('}'))
        .is_some_and(|n| (1..=10).contains(&n.len()) && n.bytes().all(|b| b.is_ascii_digit()))
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args().skip(1);
    let port: std::num::NonZeroU16 = args.next().ok_or("missing port")?.parse()?;
    let correlation = args.next().ok_or("missing correlation")?;
    if args.next().is_some()
        || !(1..=128).contains(&correlation.len())
        || !correlation
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'-' | b'_'))
    {
        return Err("invalid probe arguments".into());
    }
    let mut input = String::new();
    io::stdin().take(128).read_to_string(&mut input)?;
    if !allowed(&input) {
        return Err("expected a single synthetic focus input".into());
    }

    let runtime = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(1)
        .enable_all()
        .build()?;
    let _guard = runtime.enter();
    let exporter = LogExporter::builder()
        .with_tonic()
        .with_endpoint(format!("http://127.0.0.1:{port}"))
        .with_timeout(Duration::from_secs(3))
        .build()?;
    let count = DispatchCount::default();
    let provider = SdkLoggerProvider::builder()
        .with_resource(Resource::builder_empty().build())
        .with_log_processor(count.clone())
        .with_batch_exporter(exporter)
        .build();
    let signal = provider.logger(DISPATCH_SCOPE);
    let (outcome, before, after) = count.measure(&signal, || decode_signal(input.as_bytes()))?;

    let dispatches = after - before;
    let (decode, reason, decoded) = match outcome {
        Ok(event) => (
            "accept",
            "none",
            serde_json::json!({
                "kind": event.kind.name(), "window_id": event.window_id
            }),
        ),
        Err(DecodeError::IntegerOutOfRange) => {
            ("reject", "integer-out-of-range", serde_json::Value::Null)
        }
        Err(DecodeError::Other) => ("reject", "other", serde_json::Value::Null),
    };
    let decoded = decoded.to_string();
    let logger = provider.logger("pinnacle.conformance");
    let mut record = logger.create_log_record();
    record.set_body("decoder.observe".into());
    record.add_attribute("correlation", correlation.clone());
    record.add_attribute("input", input.clone());
    record.add_attribute("decode", decode);
    record.add_attribute("decoded", decoded.clone());
    record.add_attribute("reason", reason);
    record.add_attribute("dispatches", dispatches);
    record.add_attribute("before", before);
    record.add_attribute("after", after);
    logger.emit(record);
    let flushed = provider.force_flush();
    provider.shutdown()?;
    flushed?;

    println!(
        "{}",
        serde_json::json!({
            "correlation": correlation, "input": input, "decode": decode, "decoded": decoded, "reason": reason,
            "dispatches": dispatches, "before": before, "after": after
        })
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn detects_an_intervening_dispatch_without_counting_canaries() {
        let count = DispatchCount::default();
        let provider = SdkLoggerProvider::builder()
            .with_log_processor(count.clone())
            .build();
        let signal = provider.logger(DISPATCH_SCOPE);
        let (_, before, after) = count
            .measure(&signal, || Signal::WindowFocused.emit(&signal, 3))
            .unwrap();
        assert_eq!((before, after, count.read()), (1, 2, 3));
        assert!(count.calibrate(&provider.logger("other"), 4).is_err());
    }

    #[test]
    fn limits_inputs_before_export() {
        assert!(allowed(r#"{"kind":"window.focused","window_id":3}"#));
        assert!(!allowed(r#"{"kind":"window.focused","window_id":"3"}"#));
        assert!(!allowed(
            r#"{"kind":"window.focused","window_id":3,"title":"x"}"#
        ));
        assert!(!allowed(r#"{"kind":"window.focused","window_id":3}{}"#));
    }
}
