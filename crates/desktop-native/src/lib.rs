include!("../../../generated/native.rs");
use opentelemetry::logs::{LogRecord, Logger, LoggerProvider};
use opentelemetry::trace::TracerProvider;
use opentelemetry_otlp::{LogExporter, SpanExporter, WithExportConfig};
use opentelemetry_sdk::logs::SdkLoggerProvider;
use opentelemetry_sdk::trace::SdkTracerProvider;
use pyo3::{exceptions::{PyRuntimeError, PyValueError}, prelude::*};
use tokio::runtime::{Builder, Runtime};

fn error(e: impl std::fmt::Display) -> PyErr {
    PyRuntimeError::new_err(e.to_string())
}

#[pyclass]
struct TelemetryEngine {
    logger_provider: Option<SdkLoggerProvider>,
    tracer_provider: Option<SdkTracerProvider>,
    _runtime: Runtime,
}

#[pymethods]
impl TelemetryEngine {
    #[new]
    fn new(py: Python<'_>) -> PyResult<Self> {
        py.detach(|| {
            let runtime = Builder::new_multi_thread().worker_threads(WORKERS)
                .enable_all().build().map_err(error)?;
            let (logger_provider, tracer_provider) = {
                let _guard = runtime.enter();
                let log_exporter = LogExporter::builder().with_tonic()
                    .with_endpoint(ENDPOINT)
                    .build().map_err(error)?;
                let logger_provider = SdkLoggerProvider::builder()
                    .with_batch_exporter(log_exporter).build();
                let span_exporter = SpanExporter::builder().with_tonic()
                    .with_endpoint(ENDPOINT)
                    .build().map_err(error)?;
                let tracer_provider = SdkTracerProvider::builder()
                    .with_batch_exporter(span_exporter).build();
                (logger_provider, tracer_provider)
            };
            Ok(Self {
                logger_provider: Some(logger_provider),
                tracer_provider: Some(tracer_provider),
                _runtime: runtime,
            })
        })
    }


    fn record_signal(&self, payload: &[u8]) -> PyResult<()> {
        let event = signal_contract::decode_signal(payload)
            .map_err(|_| PyValueError::new_err("invalid signal"))?;
        let logger_provider = self.logger_provider.as_ref().ok_or_else(|| error("closed"))?;
        let tracer_provider = self.tracer_provider.as_ref().ok_or_else(|| error("closed"))?;
        event.emit(&logger_provider.logger("desktop.pinnacle"));
        event.emit_span(&tracer_provider.tracer("desktop.pinnacle"));
        Ok(())
    }

    fn record_event(&self, kind: &str, id: u32, value: u8) -> PyResult<()> {
        let field = match (kind, value) {
            ("received" | "replaced", 0..=2) => "notify.urgency",
            ("closed", 1..=4) => "notify.close_reason",
            _ => return Err(PyValueError::new_err("bad kind or value")),
        };
        if id == 0 { return Err(PyValueError::new_err("zero ID")); }
        let provider = self.logger_provider.as_ref().ok_or_else(|| error("closed"))?;
        let logger = provider.logger("desktop.notifications");
        let mut log = logger.create_log_record();
        log.set_body(format!("notification.{kind}").into());
        log.add_attribute("notify.id", i64::from(id));
        log.add_attribute(field, i64::from(value));
        logger.emit(log);
        Ok(())
    }

    fn shutdown(&mut self, py: Python<'_>) -> PyResult<()> {
        let logger_provider = self.logger_provider.take();
        let tracer_provider = self.tracer_provider.take();
        py.detach(move || {
            let log_res = logger_provider.map_or(Ok(()), |p| p.shutdown());
            let trace_res = tracer_provider.map_or(Ok(()), |p| p.shutdown());
            log_res.and(trace_res)
        }).map_err(error)?;
        Ok(())
    }
}

#[pymodule]
fn desktop_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<TelemetryEngine>()
}
