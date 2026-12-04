"""Telemetry (ADR-0025): off by default, keyless when on, and nothing from a document leaks into it.

The privacy test runs the same instrumentations as Azure (telemetry.INSTRUMENTED, psycopg, and
create_app's own FastAPI instrumentation) with an in-memory exporter, sends a document through
upload and processing, and searches all recorded spans and log records for a marker that appears in
the file name and the invoice. The noise tests keep out what would fill the daily cap or set off
alerts without a problem.
"""

import dataclasses
import io
import logging
import os
import subprocess
import sys
import uuid
import zipfile
from collections.abc import Callable, Iterator
from typing import Any, cast

import pytest
from azure.core.settings import settings as azure_settings
from azure.core.tracing.ext.opentelemetry_span import OpenTelemetrySpan
from fastapi.testclient import TestClient
from microsoft.opentelemetry import _constants as distro_constants
from opentelemetry import trace
from opentelemetry.instrumentation.httpx import HTTPX2ClientInstrumentor
from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode

from belegfluss import main, telemetry, worker
from belegfluss.extraction.fake import FakeExtractor
from belegfluss.identity import azure_credential
from belegfluss.pipeline import Services
from belegfluss.queue import DocumentQueue, Job
from belegfluss.settings import Settings
from tests.ai_answers import INVOICE_TEXT, good_answer
from tests.conftest import SignedInUser
from tests.pdfs import text_pdf
from tests.test_pipeline import CII, make_worker, upload

MARKER = "zq7marker"

# The attributes Belegfluss itself puts on the "process document" span.
OWN_ATTRIBUTES = {
    "belegfluss.document.id",
    "belegfluss.delivery",
    "belegfluss.outcome",
    "belegfluss.org_id",
    "belegfluss.document.source",
    "belegfluss.document.status",
    "belegfluss.ai.model",
    "belegfluss.ai.input_tokens",
    "belegfluss.ai.output_tokens",
    "belegfluss.ai.seconds",
}


@pytest.fixture(scope="module")
def spans() -> InMemorySpanExporter:
    """A global tracer provider that keeps spans in memory (set once per test process)."""
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    return exporter


@pytest.fixture
def recorded(
    spans: InMemorySpanExporter, monkeypatch: pytest.MonkeyPatch
) -> Iterator[InMemorySpanExporter]:
    """Instrument like Azure does. Must come before `client`: create_app then takes its telemetry
    path, as in Azure."""
    spans.clear()
    monkeypatch.setattr(main, "setup_telemetry", lambda: True)
    HTTPX2ClientInstrumentor().instrument()
    PsycopgInstrumentor().instrument()
    azure_settings.tracing_implementation = OpenTelemetrySpan
    yield spans
    azure_settings.tracing_implementation = None
    PsycopgInstrumentor().uninstrument()
    HTTPX2ClientInstrumentor().uninstrument()


# --- Configuration ---


def test_telemetry_is_off_without_a_connection_string(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APPLICATIONINSIGHTS_CONNECTION_STRING", raising=False)
    telemetry.setup_telemetry.cache_clear()
    assert telemetry.setup_telemetry() is False


def test_telemetry_signs_in_with_the_managed_identity_and_sends_only_belegfluss_logs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "InstrumentationKey=test")
    monkeypatch.setattr(
        "microsoft.opentelemetry.use_microsoft_opentelemetry", lambda **kw: calls.append(kw)
    )
    monkeypatch.setattr(PsycopgInstrumentor, "instrument", lambda self: None)
    for name in telemetry.SAMPLING:  # restored afterwards
        monkeypatch.delenv(name, raising=False)
    telemetry.setup_telemetry.cache_clear()
    try:
        assert telemetry.setup_telemetry() is True
    finally:
        telemetry.setup_telemetry.cache_clear()
    assert {name: os.environ[name] for name in telemetry.SAMPLING} == telemetry.SAMPLING

    [options] = calls
    assert options["enable_azure_monitor"] is True
    assert options["azure_monitor_exporter_credential"] is azure_credential()  # no key
    assert options["azure_monitor_enable_live_metrics"] is False
    assert options["logger_name"] == "belegfluss"
    assert options["instrumentation_options"]["openai"] == {"enabled": False}


# The real setup in a child process (it sets global providers), with a burst of spans like a
# worker start, then a job span whose parent arrived in a queue message. It exits before any export,
# and the ingestion endpoint is a closed local port, so nothing leaves the machine.
SAMPLING_CHECK = """
import os
from opentelemetry import trace
from opentelemetry.trace import NonRecordingSpan, SpanContext, TraceFlags, set_span_in_context
from belegfluss import telemetry

assert telemetry.setup_telemetry()
tracer = trace.get_tracer("check")
recorded = []
for _ in range(50):
    with tracer.start_as_current_span("burst") as span:
        recorded.append(span.is_recording())
queued = SpanContext(0x1F2E3D4C5B6A79881F2E3D4C5B6A7988, 0x1F2E3D4C5B6A7988, is_remote=True,
                     trace_flags=TraceFlags(TraceFlags.SAMPLED))
parent = set_span_in_context(NonRecordingSpan(queued))
with tracer.start_as_current_span("job", context=parent) as span:
    recorded.append(span.is_recording())
print(sum(recorded), len(recorded), flush=True)
os._exit(0)
"""


def test_every_trace_is_kept_even_in_a_burst() -> None:
    """The distro's default sampler (5 traces per second, measured over 0.1 s) dropped whole
    document jobs right after a worker started (dev, 2026-12-03)."""
    env = {
        **os.environ,
        "APPLICATIONINSIGHTS_CONNECTION_STRING": (
            "InstrumentationKey=00000000-0000-0000-0000-000000000000;"
            "IngestionEndpoint=http://127.0.0.1:9/"
        ),
        "APPLICATIONINSIGHTS_STATSBEAT_DISABLED_ALL": "true",
    }
    for name in ("OTEL_TRACES_SAMPLER", "OTEL_TRACES_SAMPLER_ARG"):
        env.pop(name, None)
    result = subprocess.run(  # noqa: S603 (a fixed script, run by this interpreter)
        [sys.executable, "-c", SAMPLING_CHECK],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert result.stdout.split() == ["51", "51"]


def test_every_library_the_distro_can_instrument_is_switched_on_or_off_on_purpose() -> None:
    # A new distro version may add libraries; each one must be decided here, not by default.
    known = set(distro_constants._SUPPORTED_INSTRUMENTED_LIBRARIES) | {"azure_sdk"}
    assert set(telemetry.INSTRUMENTED) == known


# --- Worker: errors that need a person, and the job span ---


class FakeQueue:
    def __init__(self) -> None:
        self.poisoned: list[Job] = []

    def poison(self, job: Job) -> None:
        self.poisoned.append(job)


def job(document_id: uuid.UUID | None, deliveries: int = 1) -> Job:
    return Job("message", "receipt", document_id, deliveries, {})


def handle(job_: Job, monkeypatch: pytest.MonkeyPatch) -> FakeQueue:
    monkeypatch.setattr(worker, "mark_failed", lambda *_args: None)
    queue = FakeQueue()
    w = worker.Worker(cast(Services, None), cast(DocumentQueue, cast(Any, queue)), max_deliveries=5)
    w._handle(job_)
    return queue


def test_an_unreadable_message_is_logged_as_an_error(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # Regression: it was a warning, so the alert on error logs (M5a) would not see it.
    queue = handle(job(None), monkeypatch)
    assert len(queue.poisoned) == 1
    assert [r.levelno for r in caplog.records] == [logging.ERROR]


def test_giving_up_on_a_document_is_logged_as_an_error(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # Regression: it was a warning, so the alert on error logs (M5a) would not see it.
    queue = handle(job(uuid.uuid4(), deliveries=6), monkeypatch)
    assert len(queue.poisoned) == 1
    assert [r.levelno for r in caplog.records] == [logging.ERROR]


def test_giving_up_marks_the_job_span_as_failed(
    spans: InMemorySpanExporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    spans.clear()
    document_id = uuid.uuid4()
    handle(job(document_id, deliveries=6), monkeypatch)

    [span] = spans.get_finished_spans()
    assert span.name == "process document"
    assert span.kind is SpanKind.CONSUMER
    assert span.status.status_code is StatusCode.ERROR
    assert span.attributes is not None
    assert span.attributes["belegfluss.outcome"] == "gave_up"
    assert span.attributes["belegfluss.document.id"] == str(document_id)


def test_an_unexpected_error_is_recorded_by_type_only(
    spans: InMemorySpanExporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    spans.clear()

    def explode(*_args: object) -> bool:
        raise ValueError(f"text from the document: {MARKER}")

    monkeypatch.setattr(worker, "process_document", explode)
    w = worker.Worker(cast(Services, None), cast(DocumentQueue, cast(Any, FakeQueue())))
    w._handle(job(uuid.uuid4()))

    [span] = spans.get_finished_spans()
    assert span.status.status_code is StatusCode.ERROR
    assert span.status.description == "ValueError"
    assert MARKER not in everything_in([span])


# --- Privacy: a marked document through upload and processing ---


def everything_in(spans: tuple[ReadableSpan, ...] | list[ReadableSpan]) -> str:
    """All text a span carries: name, attributes, events, links, status, resource."""
    parts: list[str] = []
    for span in spans:
        parts += [span.name, str(span.status.description), str(span.resource.attributes)]
        parts += [f"{k}={v}" for k, v in (span.attributes or {}).items()]
        for event in span.events:
            parts += [event.name, str(event.attributes)]
        parts += [str(link.attributes) for link in span.links]
    return "\n".join(parts).lower()


def marked_xml() -> bytes:
    return CII.replace(b"RE-2026-1107", f"RE-{MARKER}".encode()).replace(
        "Haustechnik Schäfer GmbH".encode(), f"Haustechnik {MARKER} GmbH".encode()
    )


def marked_answer(_prepared: object) -> Any:
    answer = good_answer()
    return answer.model_copy(
        update={
            "number": f"RE-{MARKER}",
            "seller": answer.seller.model_copy(update={"name": f"Haustechnik {MARKER} GmbH"}),
        }
    )


# --- Noise: what would fill the daily cap or set off alerts without a problem (dev, 2026-12-03) ---


def test_health_checks_are_not_traced(recorded: InMemorySpanExporter, client: TestClient) -> None:
    """Probes call /health every few seconds while the API runs."""
    assert client.get("/health").status_code == 200
    assert recorded.get_finished_spans() == ()


def test_a_request_is_one_span_from_opentelemetry_and_none_from_fastapi_itself(
    recorded: InMemorySpanExporter, client: TestClient
) -> None:
    """FastAPI's built-in telemetry would add 3 internal spans per request (and its log records
    include exception messages); the ASGI middleware would add one per send and receive."""
    assert client.get("/me").status_code == 401
    (span,) = recorded.get_finished_spans()
    assert span.kind is SpanKind.SERVER
    assert span.instrumentation_scope is not None
    assert span.instrumentation_scope.name == "opentelemetry.instrumentation.fastapi"


def test_an_idle_queue_poll_is_not_traced(
    recorded: InMemorySpanExporter, settings: Settings
) -> None:
    """The worker polls every few seconds while it runs; an empty poll says nothing."""
    queue = DocumentQueue.from_settings(settings)
    queue.ensure_exists()
    recorded.clear()
    assert list(queue.receive(max_jobs=1, visibility_timeout=30)) == []
    assert recorded.get_finished_spans() == ()


def test_starting_with_existing_queues_records_no_failed_call(
    recorded: InMemorySpanExporter, settings: Settings
) -> None:
    """In Azure the queues exist (Terraform). Creating them again raises inside the SDK, which
    counted as two failed calls per worker start: two starting workers set off the alert."""
    queue = DocumentQueue.from_settings(settings)
    queue.ensure_exists()
    recorded.clear()
    queue.ensure_exists()
    spans = recorded.get_finished_spans()
    assert spans  # the check itself is traced
    assert [s.name for s in spans if s.status.status_code is StatusCode.ERROR] == []


def test_the_api_keeps_the_azure_sdks_request_logs_out_of_its_console() -> None:
    """The SDK logs every HTTP request with its headers at INFO. In the API that was more than half
    of the console log (dev, 2026-12-03), mostly the telemetry exporter's own uploads."""
    assert logging.getLogger("azure").getEffectiveLevel() == logging.WARNING


def test_no_file_name_or_invoice_content_reaches_telemetry(
    recorded: InMemorySpanExporter,
    client: TestClient,
    sign_in: Callable[[], SignedInUser],
    settings: Settings,
    validator_url: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger=telemetry.LOGGER_NAME)
    user = sign_in()
    w = make_worker(client, settings, validator_url)
    w.services = dataclasses.replace(w.services, extractor=FakeExtractor(marked_answer))

    xml_id = upload(client, user, f"{MARKER}-rechnung.xml", marked_xml(), "application/xml")
    pdf = text_pdf([*INVOICE_TEXT, f"Kunde {MARKER}"])
    pdf_id = upload(client, user, f"{MARKER}-scan.pdf", pdf, "application/pdf")
    w.run_once()
    w.run_once()
    listed = client.get(f"/orgs/{user.org_id}/documents", headers=user.headers)
    assert listed.status_code == 200
    assert MARKER in listed.text  # the marker really went through the system

    recorded_spans = recorded.get_finished_spans()
    text = everything_in(recorded_spans)
    assert MARKER not in text
    assert "authorization" not in text and "bearer" not in text
    assert all(MARKER not in r.getMessage().lower() for r in caplog.records)

    # Every kind of span is there, so the search above covered them.
    kinds = {s.kind for s in recorded_spans}
    assert {SpanKind.SERVER, SpanKind.CLIENT, SpanKind.CONSUMER} <= kinds
    assert any(s.attributes and "db.system" in str(s.attributes) for s in recorded_spans)

    jobs = [s for s in recorded_spans if s.name == "process document"]
    assert len(jobs) == 2
    for span in jobs:
        assert span.attributes is not None
        assert set(span.attributes) <= OWN_ATTRIBUTES
        assert span.attributes["belegfluss.outcome"] == "done"
    attributes = {
        str(s.attributes["belegfluss.document.id"]): s.attributes for s in jobs if s.attributes
    }
    assert attributes[str(pdf_id)]["belegfluss.document.source"] == "ai"
    assert "belegfluss.ai.input_tokens" in attributes[str(pdf_id)]
    assert attributes[str(xml_id)]["belegfluss.document.source"] == "xml"
    assert "belegfluss.ai.model" not in attributes[str(xml_id)]

    # The upload request and the processing are one trace: the queue message carried the context.
    uploads = [s for s in recorded_spans if s.kind is SpanKind.SERVER and "POST" in s.name]
    assert {s.context.trace_id for s in jobs} <= {s.context.trace_id for s in uploads}


def test_export_and_deletion_send_no_file_name_or_invoice_content(
    recorded: InMemorySpanExporter,
    client: TestClient,
    sign_in: Callable[[], SignedInUser],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    user = sign_in()
    upload(client, user, f"{MARKER}-rechnung.xml", marked_xml(), "application/xml")
    single = upload(
        client, user, f"{MARKER}-einzeln.pdf", text_pdf([f"Rechnung {MARKER}"]), "application/pdf"
    )

    exported = client.get("/me/export", headers=user.headers)
    assert exported.status_code == 200
    data = zipfile.ZipFile(io.BytesIO(exported.content)).read("data.json").decode()
    assert MARKER in data  # the marker really is in the user's data
    one = client.delete(f"/orgs/{user.org_id}/documents/{single}", headers=user.headers)
    assert one.status_code == 204
    deleted = client.request("DELETE", "/me", headers=user.headers, json={"confirm": "DELETE"})
    assert deleted.status_code == 204

    recorded_spans = recorded.get_finished_spans()
    expected = {"GET /me/export", "DELETE /orgs/{org_id}/documents/{document_id}", "DELETE /me"}
    assert expected <= {s.name for s in recorded_spans}
    assert MARKER not in everything_in(recorded_spans)
    assert all(MARKER not in r.getMessage().lower() for r in caplog.records)
