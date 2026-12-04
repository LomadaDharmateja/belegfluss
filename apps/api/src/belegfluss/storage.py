"""Blob storage for original files. Originals are never modified (ARCHITECTURE §4)."""

import contextlib
import uuid
from typing import BinaryIO

from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError
from azure.storage.blob import BlobServiceClient, ContentSettings

from belegfluss import storage_clients
from belegfluss.settings import Settings

ORGS = "orgs/"  # every organisation's blobs live under orgs/<org_id>/


class BlobStore:
    def __init__(self, service: BlobServiceClient, container: str) -> None:
        self._container = service.get_container_client(container)

    @classmethod
    def from_settings(cls, settings: Settings) -> BlobStore:
        return cls(storage_clients.blob_service(settings), settings.blob_container)

    @staticmethod
    def org_prefix(org_id: uuid.UUID) -> str:
        return f"{ORGS}{org_id}/"

    @staticmethod
    def original_name(org_id: uuid.UUID, sha256: str) -> str:
        return f"{BlobStore.org_prefix(org_id)}originals/{sha256}"

    def put_original(self, org_id: uuid.UUID, sha256: str, data: BinaryIO, media_type: str) -> str:
        """Store the bytes under their hash. Storing the same content twice is a no-op."""
        name = self.original_name(org_id, sha256)
        try:
            self._upload(name, data, media_type)
        except ResourceNotFoundError:
            # First upload in a fresh environment: the container doesn't exist yet.
            self._create_container()
            data.seek(0)
            self._upload(name, data, media_type)
        return name

    def read(self, name: str) -> bytes:
        return self._container.download_blob(name).readall()

    def blob_names(self, prefix: str) -> list[str]:
        try:
            return list(self._container.list_blob_names(name_starts_with=prefix))
        except ResourceNotFoundError:  # no container yet: nothing stored
            return []

    def delete_original(self, name: str) -> None:
        """Delete one original. Deleting one that is already gone is fine."""
        with contextlib.suppress(ResourceNotFoundError):
            self._container.delete_blob(name, delete_snapshots="include")

    def delete_prefix(self, prefix: str) -> int:
        """Delete every blob under the prefix (an organisation's folder). Returns how many.
        Safe to repeat. Blob soft delete keeps deleted blobs 7 days in Azure (infra/environment)."""
        names = self.blob_names(prefix)
        for name in names:
            with contextlib.suppress(ResourceNotFoundError):
                self._container.delete_blob(name, delete_snapshots="include")
        return len(names)

    def org_ids_with_blobs(self) -> set[uuid.UUID]:
        """The organisations that have a folder of blobs (one listing call per 5,000)."""
        ids: set[uuid.UUID] = set()
        try:
            for item in self._container.walk_blobs(name_starts_with=ORGS, delimiter="/"):
                with contextlib.suppress(ValueError):  # not a folder of ours: leave it alone
                    ids.add(uuid.UUID(item.name.removeprefix(ORGS).rstrip("/")))
        except ResourceNotFoundError:
            return set()
        return ids

    def _upload(self, name: str, data: BinaryIO, media_type: str) -> None:
        # Same name means same SHA-256 means same bytes, so an existing blob is fine.
        with contextlib.suppress(ResourceExistsError):
            self._container.upload_blob(
                name,
                data,
                overwrite=False,
                content_settings=ContentSettings(content_type=media_type),
            )

    def _create_container(self) -> None:
        with contextlib.suppress(ResourceExistsError):
            self._container.create_container()
