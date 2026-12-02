"""Telemetry to Application Insights through OpenTelemetry (ADR-0025).

Off unless APPLICATIONINSIGHTS_CONNECTION_STRING is set, which happens only in Azure (not locally,
not in CI). The app's managed identity signs in to the ingestion endpoint: no key exists.

What is recorded (ARCHITECTURE §7), checked by tests/test_telemetry.py with a marked document:
- spans of the instrumented libraries (INSTRUMENTED): API requests (route, status, duration; no
  bodies, no headers), outgoing HTTP calls (validator, Azure OpenAI), Azure SDK calls (blob,
  queue) and database queries (SQL text with placeholders, never the values);
- records of the "belegfluss" loggers, which by rule never contain file names or invoice content;
- the attributes set by `describe_document` and the worker: IDs and categories only.
Belegfluss never records exception messages itself (they could contain document content), only
exception type names.
"""

import os
import uuid
from functools import cache

from opentelemetry import trace

from belegfluss.extraction import Extraction

tracer = trace.get_tracer("belegfluss")

LOGGER_NAME = "belegfluss"

# The distro's libraries, on or off. OpenAI is off: its instrumentation covers chat completions
# and embeddings, but Belegfluss uses the Responses API; model and tokens are recorded below.
INSTRUMENTED = {
    "fastapi": True,
    "httpx2": True,
    "azure_sdk": True,
    "django": False,
    "flask": False,
    "httpx": False,
    "psycopg2": False,
    "requests": False,
    "urllib": False,
    "urllib3": False,
    "langchain": False,
    "openai": False,
    "openai_agents": False,
    "semantic_kernel": False,
    "agent_framework": False,
}


@cache
def setup_telemetry() -> bool:
    """Start sending telemetry if Application Insights is configured. Runs once per process."""
    if not os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING"):
        return False
    from microsoft.opentelemetry import use_microsoft_opentelemetry
    from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor

    from belegfluss.identity import azure_credential

    use_microsoft_opentelemetry(
        enable_azure_monitor=True,
        azure_monitor_exporter_credential=azure_credential(),
        azure_monitor_enable_live_metrics=False,
        logger_name=LOGGER_NAME,
        instrumentation_options={name: {"enabled": on} for name, on in INSTRUMENTED.items()},
    )
    PsycopgInstrumentor().instrument()  # psycopg 3; the distro only bundles psycopg2
    return True


def describe_document(
    *, org_id: uuid.UUID, source: str | None, status: str, ai: Extraction | None
) -> None:
    """Add what processing found to the current span: categories and numbers, never content."""
    span = trace.get_current_span()
    span.set_attribute("belegfluss.org_id", str(org_id))
    span.set_attribute("belegfluss.document.source", source or "none")
    span.set_attribute("belegfluss.document.status", status)
    if ai is not None:
        span.set_attribute("belegfluss.ai.model", ai.model)
        span.set_attribute("belegfluss.ai.input_tokens", ai.input_tokens)
        span.set_attribute("belegfluss.ai.output_tokens", ai.output_tokens)
        span.set_attribute("belegfluss.ai.seconds", ai.seconds)
