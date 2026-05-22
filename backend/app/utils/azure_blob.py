"""Azure Blob Storage helpers: upload, download, SAS URL generation."""

from __future__ import annotations

import logging
import os
import pathlib
from datetime import datetime, timedelta, timezone
from typing import Optional

from azure.storage.blob import (
    BlobSasPermissions,
    BlobServiceClient,
    ContentSettings,
    generate_blob_sas,
)

from app.config import settings

logger = logging.getLogger(__name__)

# Local fallback storage directory for dev/test when Azure credentials are placeholders
_LOCAL_STORE = pathlib.Path(os.getenv("LOCAL_BLOB_DIR", "/tmp/clauseguard_blobs"))


def _is_placeholder_connection() -> bool:
    """Return True when Azure credentials contain placeholder values."""
    conn = settings.AZURE_STORAGE_CONNECTION_STRING or ""
    return "placeholder" in conn.lower() or "AccountKey=placeholder" in conn


def _get_service_client() -> BlobServiceClient:
    """Create a BlobServiceClient from the connection string."""
    return BlobServiceClient.from_connection_string(
        settings.AZURE_STORAGE_CONNECTION_STRING
    )


async def upload_file(
    data: bytes,
    blob_name: str,
    content_type: str = "application/octet-stream",
) -> str:
    """Upload raw bytes to Azure Blob Storage (or local fallback in dev).

    Args:
        data: File content as bytes.
        blob_name: Destination blob path within the container.
        content_type: MIME type of the uploaded file.

    Returns:
        Full blob URL (without SAS token).
    """
    if _is_placeholder_connection():
        # Development fallback: store locally
        dest = _LOCAL_STORE / blob_name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        local_url = f"local://{settings.AZURE_BLOB_CONTAINER}/{blob_name}"
        logger.info("Dev fallback – stored locally: %s (%d bytes)", blob_name, len(data))
        return local_url

    try:
        service = _get_service_client()
        blob_client = service.get_blob_client(
            container=settings.AZURE_BLOB_CONTAINER, blob=blob_name
        )
        blob_client.upload_blob(
            data,
            overwrite=True,
            content_settings=ContentSettings(content_type=content_type),
        )
        blob_url = blob_client.url
        logger.info("Uploaded blob: %s (%d bytes)", blob_name, len(data))
        return blob_url
    except Exception as exc:
        logger.error("Failed to upload blob %s: %s", blob_name, exc, exc_info=True)
        raise


async def download_file(blob_name: str) -> bytes:
    """Download a blob as bytes (or local fallback in dev).

    Args:
        blob_name: Blob path within the container.

    Returns:
        File content as bytes.
    """
    if _is_placeholder_connection():
        dest = _LOCAL_STORE / blob_name
        if dest.exists():
            data = dest.read_bytes()
            logger.info("Dev fallback – read locally: %s (%d bytes)", blob_name, len(data))
            return data
        raise FileNotFoundError(f"Local blob not found: {blob_name}")

    try:
        service = _get_service_client()
        blob_client = service.get_blob_client(
            container=settings.AZURE_BLOB_CONTAINER, blob=blob_name
        )
        downloader = blob_client.download_blob()
        data = downloader.readall()
        logger.info("Downloaded blob: %s (%d bytes)", blob_name, len(data))
        return data  # type: ignore[return-value]
    except Exception as exc:
        logger.error("Failed to download blob %s: %s", blob_name, exc, exc_info=True)
        raise


def generate_sas_url(
    blob_name: str,
    expiry_hours: int = 1,
    permission: str = "r",
) -> str:
    """Generate a time-limited SAS URL for a blob.

    Args:
        blob_name: Blob path within the container.
        expiry_hours: Number of hours the SAS URL remains valid.
        permission: Azure SAS permission string (default "r" = read).

    Returns:
        SAS URL string.
    """
    try:
        service = _get_service_client()
        account_name = service.account_name
        account_key = service.credential.account_key

        expiry = datetime.now(timezone.utc) + timedelta(hours=expiry_hours)

        sas_token = generate_blob_sas(
            account_name=account_name,
            container_name=settings.AZURE_BLOB_CONTAINER,
            blob_name=blob_name,
            account_key=account_key,
            permission=BlobSasPermissions(read="r" in permission),
            expiry=expiry,
        )

        blob_client = service.get_blob_client(
            container=settings.AZURE_BLOB_CONTAINER, blob=blob_name
        )
        sas_url = f"{blob_client.url}?{sas_token}"
        logger.debug("Generated SAS URL for %s (expires %s)", blob_name, expiry.isoformat())
        return sas_url
    except Exception as exc:
        logger.error("Failed to generate SAS URL for %s: %s", blob_name, exc, exc_info=True)
        raise


async def delete_blob(blob_name: str) -> None:
    """Soft-delete a blob (or remove local file in dev).

    Args:
        blob_name: Blob path within the container.
    """
    if _is_placeholder_connection():
        dest = _LOCAL_STORE / blob_name
        if dest.exists():
            dest.unlink()
            logger.info("Dev fallback – deleted locally: %s", blob_name)
        return

    try:
        service = _get_service_client()
        blob_client = service.get_blob_client(
            container=settings.AZURE_BLOB_CONTAINER, blob=blob_name
        )
        blob_client.delete_blob(delete_snapshots="include")
        logger.info("Deleted blob: %s", blob_name)
    except Exception as exc:
        logger.error("Failed to delete blob %s: %s", blob_name, exc, exc_info=True)
        raise
