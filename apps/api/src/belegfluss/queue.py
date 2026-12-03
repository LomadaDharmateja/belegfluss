"""Processing jobs on Azure Storage Queue (Azurite locally), ADR-0004.

A message carries only the document ID, plus the W3C trace context of the request that sent it
(random IDs, ADR-0025), so processing appears in the same trace as the upload. The database status
is the source of truth; the queue only says "please look at this document". Messages that keep
failing go to `<queue>-poison`.
"""

import contextlib
import json
import uuid
from collections.abc import Iterator
from dataclasses import dataclass

from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError
from azure.storage.queue import QueueClient
from opentelemetry import propagate

from belegfluss import storage_clients
from belegfluss.settings import Settings

TRACE_FIELDS = ("traceparent", "tracestate")


@dataclass(frozen=True)
class Job:
    message_id: str
    pop_receipt: str
    document_id: uuid.UUID | None  # None if the message is unreadable
    deliveries: int  # how often the message has been received, including this time
    trace_context: dict[str, str]  # TRACE_FIELDS of the sender; empty if telemetry is off


class DocumentQueue:
    def __init__(self, queue: QueueClient, poison: QueueClient) -> None:
        self._queue = queue
        self._poison = poison

    @classmethod
    def from_settings(cls, settings: Settings) -> DocumentQueue:
        name = settings.queue_name
        return cls(
            storage_clients.queue_client(settings, name),
            storage_clients.queue_client(settings, f"{name}-poison"),
        )

    def ensure_exists(self) -> None:
        """Create missing queues (locally; in Azure, Terraform creates them).

        Checks first: creating an existing queue raises inside the SDK, which telemetry records as
        a failed call."""
        for client in (self._queue, self._poison):
            try:
                client.get_queue_properties()
            except ResourceNotFoundError:
                # Another process may have created it meanwhile.
                with contextlib.suppress(ResourceExistsError):
                    client.create_queue()

    def send(self, document_id: uuid.UUID) -> None:
        message = {"document_id": str(document_id)}
        propagate.inject(message)  # adds nothing when telemetry is off
        content = json.dumps(message)
        try:
            self._queue.send_message(content)
        except ResourceNotFoundError:
            self.ensure_exists()
            self._queue.send_message(content)

    def receive(self, max_jobs: int, visibility_timeout: int) -> Iterator[Job]:
        """Received messages stay invisible for `visibility_timeout` seconds; delete when done.

        Not traced: the worker polls every few seconds while it runs, and a job has its own span."""
        for message in self._queue.receive_messages(
            max_messages=max_jobs,
            visibility_timeout=visibility_timeout,
            tracing_options={"enabled": False},
        ):
            document_id, trace_context = _parse(message.content)
            yield Job(
                message_id=message.id,
                pop_receipt=message.pop_receipt or "",
                document_id=document_id,
                deliveries=message.dequeue_count or 1,
                trace_context=trace_context,
            )

    def retry_later(self, job: Job, delay_seconds: int) -> None:
        """Make the message visible again after `delay_seconds` (instead of the long timeout)."""
        self._queue.update_message(
            job.message_id, job.pop_receipt, visibility_timeout=delay_seconds
        )

    def delete(self, job: Job) -> None:
        self._queue.delete_message(job.message_id, job.pop_receipt)

    def poison(self, job: Job) -> None:
        """Move a job that keeps failing to the poison queue (kept for inspection)."""
        self._poison.send_message(json.dumps({"document_id": str(job.document_id)}))
        self.delete(job)

    def peek_poison(self) -> list[str]:
        return [m.content for m in self._poison.peek_messages(max_messages=32)]


def _parse(content: object) -> tuple[uuid.UUID | None, dict[str, str]]:
    try:
        message = json.loads(str(content))
        document_id = uuid.UUID(message["document_id"])
    except ValueError, KeyError, TypeError:
        return None, {}
    return document_id, {k: str(message[k]) for k in TRACE_FIELDS if k in message}
