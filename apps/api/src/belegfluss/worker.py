"""Background worker (ADR-0004). Run with: python -m belegfluss.worker

- takes jobs from the queue and processes documents (pipeline.py)
- transient errors (validator or storage unavailable, for example still starting): the message
  becomes visible again after a short delay and is retried
- after MAX_DELIVERIES attempts the document becomes `failed`; the message goes to the poison queue
- a sweeper re-enqueues documents stuck in `received` (enqueue failed) or `processing` (crashed),
  and removes blob folders of deleted organisations (an account deletion whose file cleanup failed,
  or an upload that raced it; ADR-0027)

Logs contain document IDs and error types only, never file names or invoice content. ERROR means
"a person should look" (the alert on error logs fires on it); expected outcomes are INFO or WARNING.
Each job is one "process document" span (ADR-0025), in the trace of the request that sent it.
"""

import logging
import signal
import time
from datetime import UTC, datetime, timedelta
from types import FrameType

from azure.core.exceptions import AzureError
from opentelemetry import propagate
from opentelemetry.trace import Span, SpanKind, StatusCode
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import OperationalError

from belegfluss.db import make_session_factory
from belegfluss.extraction import Extractor, ExtractorUnavailableError
from belegfluss.models import Document, DocumentStatus, Organization
from belegfluss.pipeline import Services, mark_failed, process_document
from belegfluss.queue import DocumentQueue, Job
from belegfluss.settings import Settings
from belegfluss.storage import BlobStore
from belegfluss.telemetry import setup_telemetry, tracer
from belegfluss.validation import ValidatorClient, ValidatorUnavailableError

logger = logging.getLogger("belegfluss.worker")

MAX_DELIVERIES = 5
# One message at a time, hidden long enough for the slowest document (AI attempts + validator, see
# tests/test_worker_unit.py). More throughput comes from more worker replicas (KEDA), not batches.
JOBS_PER_RECEIVE = 1
VISIBILITY_TIMEOUT_SECONDS = 900
RETRY_DELAY_SECONDS = 30  # after a transient error; a validator scaled to zero needs a moment
STUCK_IN_RECEIVED = timedelta(minutes=2)
STUCK_IN_PROCESSING = timedelta(minutes=15)
SWEEP_EVERY_SECONDS = 60
# A guard against a bug that sees every organisation as deleted: at most this many folders per run
# (Azure keeps deleted blobs 7 days in soft delete, so a mistake can still be undone).
MAX_ORPHAN_ORGS_PER_SWEEP = 10
IDLE_SLEEP_SECONDS = 2.0
TRANSIENT = (ValidatorUnavailableError, ExtractorUnavailableError, AzureError, OperationalError)


class Worker:
    def __init__(
        self,
        services: Services,
        queue: DocumentQueue,
        *,
        visibility_timeout: int = VISIBILITY_TIMEOUT_SECONDS,
        retry_delay: int = RETRY_DELAY_SECONDS,
        max_deliveries: int = MAX_DELIVERIES,
    ) -> None:
        self.services = services
        self.queue = queue
        self.visibility_timeout = visibility_timeout
        self.retry_delay = retry_delay
        self.max_deliveries = max_deliveries

    def run_once(self) -> int:
        """Handle the jobs that are waiting now. Returns how many were received."""
        jobs = list(
            self.queue.receive(
                max_jobs=JOBS_PER_RECEIVE, visibility_timeout=self.visibility_timeout
            )
        )
        for job in jobs:
            self._handle(job)
        return len(jobs)

    def _handle(self, job: Job) -> None:
        # Exceptions are not recorded on the span: their text could contain document content.
        with tracer.start_as_current_span(
            "process document",
            context=propagate.extract(job.trace_context),
            kind=SpanKind.CONSUMER,
            attributes={
                "belegfluss.document.id": str(job.document_id),
                "belegfluss.delivery": job.deliveries,
            },
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            outcome = self._process(job, span)
            span.set_attribute("belegfluss.outcome", outcome)

    def _process(self, job: Job, span: Span) -> str:
        if job.document_id is None:
            logger.error("unreadable queue message moved to poison queue")
            self.queue.poison(job)
            span.set_status(StatusCode.ERROR, "unreadable message")
            return "unreadable"
        if job.deliveries > self.max_deliveries:
            logger.error(
                "document %s: giving up after %d attempts", job.document_id, job.deliveries - 1
            )
            mark_failed(job.document_id, self.services, "processing.gave_up")
            self.queue.poison(job)
            span.set_status(StatusCode.ERROR, "gave up")
            return "gave_up"
        try:
            processed = process_document(job.document_id, self.services)
        except TRANSIENT as exc:
            logger.warning("document %s: will retry (%s)", job.document_id, type(exc).__name__)
            self.queue.retry_later(job, self.retry_delay)
            return "retry"
        except Exception as exc:
            # Unexpected (a bug). Type only: exception text could contain document content.
            logger.error("document %s: unexpected %s", job.document_id, type(exc).__name__)
            span.set_status(StatusCode.ERROR, type(exc).__name__)
            return "error"
        self.queue.delete(job)
        return "done" if processed else "skipped"

    def sweep(self, now: datetime) -> int:
        """Re-enqueue documents that have waited too long. Returns how many."""
        with self.services.session_factory.begin() as session:
            stuck = session.scalars(
                select(Document)
                .where(
                    or_(
                        and_(
                            Document.status == DocumentStatus.RECEIVED,
                            Document.status_changed_at < now - STUCK_IN_RECEIVED,
                        ),
                        and_(
                            Document.status == DocumentStatus.PROCESSING,
                            Document.status_changed_at < now - STUCK_IN_PROCESSING,
                        ),
                    )
                )
                .with_for_update(skip_locked=True)
                .limit(100)
            ).all()
            for document in stuck:
                document.status_changed_at = now  # so the next sweep doesn't send it again at once
            ids = [document.id for document in stuck]
        for document_id in ids:
            self.queue.send(document_id)
        if ids:
            logger.info("sweeper re-enqueued %d document(s)", len(ids))
        return len(ids)

    def remove_orphan_blobs(self) -> int:
        """Delete the blob folders of organisations that no longer exist. Returns how many."""
        store = self.services.blob_store
        with_blobs = store.org_ids_with_blobs()
        if not with_blobs:
            return 0
        with self.services.session_factory() as session:
            existing = set(
                session.scalars(select(Organization.id).where(Organization.id.in_(with_blobs)))
            )
        orphans = sorted(with_blobs - existing)
        if len(orphans) > MAX_ORPHAN_ORGS_PER_SWEEP:
            logger.warning(
                "%d blob folders without an organisation; removing %d this time",
                len(orphans),
                MAX_ORPHAN_ORGS_PER_SWEEP,
            )
        removed = orphans[:MAX_ORPHAN_ORGS_PER_SWEEP]
        for org_id in removed:
            store.delete_prefix(BlobStore.org_prefix(org_id))
        if removed:
            logger.info("sweeper removed the files of %d deleted organisation(s)", len(removed))
        return len(removed)


def build_extractor(settings: Settings) -> Extractor | None:
    if not settings.openai_endpoint:
        return None
    from belegfluss.extraction.azure_openai import AzureOpenAIExtractor  # needs Azure sign-in

    return AzureOpenAIExtractor(
        settings.openai_endpoint, settings.openai_deployment, settings.ai_reasoning_effort
    )


def build(settings: Settings) -> Worker:
    _engine, session_factory = make_session_factory(  # serves every organisation (ADR-0038)
        settings.database_url, settings.database_entra_auth, system=True
    )
    services = Services(
        session_factory=session_factory,
        blob_store=BlobStore.from_settings(settings),
        validator=ValidatorClient(settings.validator_url),
        validator_config=settings.validator_config,
        max_pdf_pages=settings.max_pdf_pages,
        extractor=build_extractor(settings),
        ai_max_pages=settings.ai_max_pages,
    )
    queue = DocumentQueue.from_settings(settings)
    queue.ensure_exists()
    return Worker(services, queue)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # The Azure SDK logs every HTTP request with headers at INFO: noise, and storage paths.
    logging.getLogger("azure").setLevel(logging.WARNING)
    setup_telemetry()
    worker = build(Settings())
    running = True

    def stop(_signum: int, _frame: FrameType | None) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    logger.info("worker started")
    last_sweep = 0.0
    while running:
        try:
            if time.monotonic() - last_sweep >= SWEEP_EVERY_SECONDS:
                worker.sweep(datetime.now(UTC))
                worker.remove_orphan_blobs()
                last_sweep = time.monotonic()
            if worker.run_once() == 0:
                time.sleep(IDLE_SLEEP_SECONDS)
        except TRANSIENT as exc:
            logger.warning("infrastructure unavailable (%s), waiting", type(exc).__name__)
            time.sleep(IDLE_SLEEP_SECONDS * 5)
    logger.info("worker stopped")


if __name__ == "__main__":
    main()
