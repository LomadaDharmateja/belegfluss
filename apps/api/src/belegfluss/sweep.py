"""One sweep, then exit: python -m belegfluss.sweep (ADR-0004, ADR-0021).

In Azure the worker scales to zero when the queue is empty, so the sweep built into its loop doesn't
run. A scheduled Container Apps job runs this instead. It re-enqueues documents that have waited too
long; the worker (woken up by the queue) then processes them. It also removes the files of deleted
organisations that an account deletion left behind (ADR-0027), and old email-inbox rows: replay
protection after 2 days, activity after 90 days (ADR-0031).
"""

import logging
from datetime import UTC, datetime

from belegfluss import inbound
from belegfluss.settings import Settings
from belegfluss.telemetry import setup_telemetry, tracer
from belegfluss.worker import build

logger = logging.getLogger("belegfluss.sweep")


def run(settings: Settings) -> int:
    worker = build(settings)
    now = datetime.now(UTC)
    requeued = worker.sweep(now)
    worker.remove_orphan_blobs()
    with worker.services.session_factory.begin() as session:
        inbound.purge_old(session, now)
    return requeued


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)
    setup_telemetry()  # sent when the process exits (the SDK flushes at exit)
    with tracer.start_as_current_span(
        "sweep", record_exception=False, set_status_on_exception=False
    ) as span:
        count = run(Settings())
        span.set_attribute("belegfluss.requeued", count)
    logger.info("sweep done: %d document(s) re-enqueued", count)


if __name__ == "__main__":
    main()
