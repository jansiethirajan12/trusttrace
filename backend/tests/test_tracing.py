import sys

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from trusttrace.settings import SettingsError
from trusttrace.tracing import start_tracing

PARENT = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"


@pytest.fixture
def spans():
    """Collects finished spans in memory instead of sending them anywhere."""
    if not isinstance(trace.get_tracer_provider(), TracerProvider):
        trace.set_tracer_provider(TracerProvider())
    exporter = InMemorySpanExporter()
    trace.get_tracer_provider().add_span_processor(SimpleSpanProcessor(exporter))
    return exporter.get_finished_spans


def test_a_request_is_one_trace_with_its_steps_inside(running, spans):
    running.app.state.analyses._done.clear()
    running.viewer.get("/identities/agent:ledger-sweeper", headers={"traceparent": PARENT})
    outer = next(s for s in spans() if s.kind == trace.SpanKind.SERVER)
    steps = [s for s in spans() if s is not outer]
    assert outer.name == "GET /identities/{id}" and outer.attributes["http.response.status_code"] == 200
    assert trace.format_trace_id(outer.context.trace_id) in PARENT
    assert {"load snapshot", "analyse company"} <= {s.name for s in steps}
    assert all(s.context.trace_id == outer.context.trace_id for s in steps)
    assert "sweeper" not in "".join(s.to_json() for s in spans())


def test_an_error_is_marked_without_its_text(running, spans, monkeypatch):
    def broken(*_):
        raise RuntimeError("user bob, server 10.0.0.5")

    running.app.state.analyses._done.clear()
    monkeypatch.setattr("trusttrace.api.analysis.Analysis", broken)
    assert running.viewer.get("/overview").status_code == 500
    marked = [s for s in spans() if s.status.status_code == trace.StatusCode.ERROR]
    assert {s.attributes["error.type"] for s in marked} == {"RuntimeError"} and len(marked) == 2
    assert "10.0.0.5" not in "".join(s.to_json() for s in spans())


def test_nothing_is_sent_unless_a_collector_is_named(monkeypatch):
    assert start_tracing({}) is False
    monkeypatch.setitem(sys.modules, "opentelemetry.exporter.otlp.proto.http.trace_exporter", None)
    with pytest.raises(SettingsError, match="tracing"):
        start_tracing({"OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:4318"})
