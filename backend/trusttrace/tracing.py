"""Optional tracing with OpenTelemetry: how long did each step inside one request take?

A trace is a tree of spans, and a span is one step with a start and an end. Without a collector (a program that receives
traces, such as Jaeger) nothing is recorded and this costs almost nothing. To turn it on, install the extra packages with
`pip install -e ".[tracing]"` and set the standard variable OTEL_EXPORTER_OTLP_ENDPOINT, for example http://127.0.0.1:4318.

Spans follow the same rules as the log: patterns of addresses, sizes and outcomes, never names or what somebody typed.
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping
from contextlib import contextmanager

from opentelemetry import context, propagate, trace

from .settings import SettingsError

tracer = trace.get_tracer("trusttrace")
VARIABLES = ("OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")


def start_tracing(env: Mapping[str, str] = os.environ) -> bool:
    """Sends traces if a collector is configured. The address and all other options use OpenTelemetry's own variables."""
    if not any(env.get(v) for v in VARIABLES):
        return False
    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        raise SettingsError('tracing is switched on but not installed. Run: pip install -e ".[tracing]"') from None
    if not isinstance(trace.get_tracer_provider(), TracerProvider):  # it can be set only once per process
        name = env.get("OTEL_SERVICE_NAME") or "trusttrace-api"
        provider = TracerProvider(resource=Resource.create({"service.name": name}))
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
        trace.set_tracer_provider(provider)
    return True


@contextmanager
def request_span(method: str, headers: list[tuple[bytes, bytes]]) -> Iterator[trace.Span]:
    """The outermost span. If the caller already has a trace, this one becomes part of it."""
    sent = {k.decode("latin-1"): v.decode("latin-1") for k, v in headers if k in (b"traceparent", b"tracestate")}
    token = context.attach(propagate.extract(sent))
    try:
        # Exceptions are not copied into spans: their text may name people or addresses. The log has them
        with tracer.start_as_current_span(method, kind=trace.SpanKind.SERVER, record_exception=False,
                                          set_status_on_exception=False) as span:
            yield span
    finally:
        context.detach(token)


@contextmanager
def step(name: str, **attributes: str | int | float | bool) -> Iterator[None]:
    """One named step inside a request."""
    with tracer.start_as_current_span(name, attributes=attributes, record_exception=False,
                                      set_status_on_exception=False) as span:
        try:
            yield
        except Exception as e:
            failed(span, type(e).__name__)
            raise


def failed(span: trace.Span, kind: str) -> None:
    """Only the kind of the error, for the same reason as above."""
    span.set_attribute("error.type", kind)
    span.set_status(trace.StatusCode.ERROR)


def current_trace() -> str | None:
    """The id of the present trace, so that a log line and a trace can be matched."""
    found = trace.get_current_span().get_span_context()
    return trace.format_trace_id(found.trace_id) if found.is_valid else None
