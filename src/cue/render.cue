package desktop

import "strings"

_py:       strings.Join([for _, label in signals {"'\(label)'"}], ", ")
_variants: strings.Join([for method, label in signals {"#[serde(rename = \"\(label)\")] \(method)"}], ", ")
_arms:     strings.Join([for method, label in signals {"            Self::\(method) => \"\(label)\","}], "\n")
_routes:   strings.Join([for method, label in signals {"    '\(method)': '\(label)',"}], "\n")

plan: {
	tool: "desktop"
	create: "generated/events.py": encoding: "text"
	create: "generated/events.rs": encoding: "text"
	create: {
		"generated/routes.json": contents: {policy: profile, methods: checked, events: signals, control: controls}
		"generated/events.py": contents: """
			from typing import Literal
			from pydantic import BaseModel, ConfigDict, Field

			class Event(BaseModel):
			    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
			    kind: Literal[\(_py)]
			    window_id: int = Field(ge=0, le=\(_max))

			ROUTES = {
			\(_routes)
			}

			def project(method, message):
			    if message.DESCRIPTOR.full_name != f'pinnacle.signal.v1.{method}Response':
			        raise ValueError('unexpected wire message')
			    return Event(kind=ROUTES[method], window_id=message.window_id)

			"""
		"generated/events.rs": contents: """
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
			pub enum Signal { \(_variants) }
			impl Signal {
			    pub fn name(self) -> &'static str {
			        match self {
			\(_arms)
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

			"""
	}
}
