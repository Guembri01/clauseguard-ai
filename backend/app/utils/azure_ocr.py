"""Azure Document Intelligence (Form Recognizer) client wrapper."""

from __future__ import annotations

import asyncio
import logging
import os
import pathlib
from typing import Any, Dict, List

from app.config import settings

logger = logging.getLogger(__name__)

_LOCAL_STORE = pathlib.Path(os.getenv("LOCAL_BLOB_DIR", "/tmp/clauseguard_blobs"))


def _resolve_local_path(blob_url: str) -> pathlib.Path:
    """Convert a local:// URL to a filesystem path.

    URL format:  local://{container}/{org_id}/{contract_id}/{filename}
    Storage format: {LOCAL_STORE}/{org_id}/{contract_id}/{filename}
    (azure_blob.py stores as _LOCAL_STORE / blob_name, where blob_name
     does NOT include the container prefix)
    """
    without_scheme = blob_url[len("local://"):]  # "{container}/org/id/file"
    # Strip the container (first path segment)
    parts = without_scheme.split("/", 1)
    blob_name = parts[1] if len(parts) > 1 else without_scheme
    return _LOCAL_STORE / blob_name


def _run_azure_ocr_sync(blob_url: str) -> Dict[str, Any]:
    """Synchronous OCR call — runs in a thread via asyncio.to_thread()."""
    from azure.ai.documentintelligence import DocumentIntelligenceClient
    from azure.ai.documentintelligence.models import AnalyzeDocumentRequest
    from azure.core.credentials import AzureKeyCredential

    client = DocumentIntelligenceClient(
        endpoint=settings.AZURE_DOC_INTELLIGENCE_ENDPOINT,
        credential=AzureKeyCredential(settings.AZURE_DOC_INTELLIGENCE_KEY),
    )

    if blob_url.startswith("local://"):
        file_path = _resolve_local_path(blob_url)
        file_bytes = file_path.read_bytes()
        suffix = file_path.suffix.lower()
        mime_map = {
            ".pdf":  "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".tiff": "image/tiff",
            ".tif":  "image/tiff",
            ".png":  "image/png",
            ".jpg":  "image/jpeg",
            ".jpeg": "image/jpeg",
        }
        content_type = mime_map.get(suffix, "application/pdf")
        # SDK: begin_analyze_document(model_id, body, *, content_type=...)
        poller = client.begin_analyze_document(
            "prebuilt-layout",
            file_bytes,
            content_type=content_type,
        )
    else:
        poller = client.begin_analyze_document(
            "prebuilt-layout",
            AnalyzeDocumentRequest(url_source=blob_url),
        )

    result = poller.result()

    paragraphs: List[Dict[str, Any]] = []
    para_index = 0
    if result.paragraphs:
        for para in result.paragraphs:
            page_num = None
            if para.bounding_regions:
                page_num = para.bounding_regions[0].page_number
            confidence = getattr(para, "confidence", None)
            paragraphs.append({
                "text": para.content or "",
                "page_number": page_num,
                "paragraph_index": para_index,
                "confidence": float(confidence) if confidence is not None else 1.0,
            })
            para_index += 1

    tables: List[Dict[str, Any]] = []
    if result.tables:
        for tbl in result.tables:
            cells = [
                {"row_index": c.row_index, "column_index": c.column_index, "content": c.content}
                for c in tbl.cells
            ]
            tables.append({"row_count": tbl.row_count, "column_count": tbl.column_count, "cells": cells})

    page_count = len(result.pages) if result.pages else 1
    logger.info("OCR completed: %d paragraphs, %d tables, %d pages", len(paragraphs), len(tables), page_count)
    return {"paragraphs": paragraphs, "tables": tables, "page_count": page_count}


async def extract_document_content(blob_url: str) -> Dict[str, Any]:
    """Extract structured content from a document (async, Azure OCR or local file).

    Handles both Azure Blob URLs and local:// dev-fallback URLs.
    The blocking SDK call is offloaded to a thread pool so it doesn't
    block the event loop.

    Args:
        blob_url: Azure Blob URL or local:// dev path.

    Returns:
        Dictionary with paragraphs, tables, page_count.
    """
    try:
        return await asyncio.to_thread(_run_azure_ocr_sync, blob_url)
    except Exception as exc:
        logger.error("Azure OCR failed for %s: %s", blob_url, exc, exc_info=True)
        raise
