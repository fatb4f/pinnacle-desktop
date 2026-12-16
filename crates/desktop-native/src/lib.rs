include!("../../../generated/native.rs");
use opentelemetry::logs::{LogRecord, Logger, LoggerProvider};
use opentelemetry_otlp::{LogExporter, WithExportConfig};
use opentelemetry_sdk::logs::SdkLoggerProvider;
use pyo3::{exceptions::{PyRuntimeError, PyValueError}, prelude::*};
use tokio::runtime::{Builder, Runtime};

fn error(e: impl std::fmt::Display) -> PyErr {
    PyRuntimeError::new_err(e.to_string())
}

#[pyclass]
struct TelemetryEngine {
    provider: Option<SdkLoggerProvider>,
    _runtime: Runtime,
}

#[pymethods]
impl TelemetryEngine {
    #[new]
    fn new(py: Python<'_>) -> PyResult<Self> {
        py.detach(|| {
            let runtime = Builder::new_multi_thread().worker_threads(WORKERS)
                .enable_all().build().map_err(error)?;
            let provider = {
                let _guard = runtime.enter();
                let exporter = LogExporter::builder().with_tonic()
                    .with_endpoint(ENDPOINT)
                    .build().map_err(error)?;
                SdkLoggerProvider::builder().with_batch_exporter(exporter).build()
            };
            Ok(Self { provider: Some(provider), _runtime: runtime })
        })
    }


    fn record_signal(&self, payload: &[u8]) -> PyResult<()> {
        let event: signal_contract::Event = serde_json::from_slice(payload)
            .map_err(|_| PyValueError::new_err("invalid signal"))?;
        let provider = self.provider.as_ref().ok_or_else(|| error("closed"))?;
        event.emit(&provider.logger("desktop.pinnacle"));
        Ok(())
    }

    fn record_event(&self, kind: &str, id: u32, value: u8) -> PyResult<()> {
        let field = match (kind, value) {
            ("received" | "replaced", 0..=2) => "notify.urgency",
            ("closed", 1..=4) => "notify.close_reason",
            _ => return Err(PyValueError::new_err("bad kind or value")),
        };
        if id == 0 { return Err(PyValueError::new_err("zero ID")); }
        let provider = self.provider.as_ref().ok_or_else(|| error("closed"))?;
        let logger = provider.logger("desktop.notifications");
        let mut log = logger.create_log_record();
        log.set_body(format!("notification.{kind}").into());
        log.add_attribute("notify.id", i64::from(id));
        log.add_attribute(field, i64::from(value));
        logger.emit(log);
        Ok(())
    }

    fn shutdown(&mut self, py: Python<'_>) -> PyResult<()> {
        if let Some(provider) = self.provider.take() {
            py.detach(move || provider.shutdown()).map_err(error)?;
        }
        Ok(())
    }
}

#[pymodule]
fn desktop_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<TelemetryEngine>()
}
