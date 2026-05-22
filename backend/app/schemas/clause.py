"""Contract clause schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class ClauseOut(BaseModel):
    """Clause as returned by the API."""

    id: uuid.UUID
    contract_id: uuid.UUID
    contract_version: int
    clause_type: str
    clause_text: str
    page_number: Optional[int]
    paragraph_index: Optional[int]
    ocr_confidence: Optional[float]
    classification_confidence: Optional[float]
    pinecone_vector_id: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class ClauseListOut(BaseModel):
    """Paginated clause list."""

    items: List[ClauseOut]
    total: int
    page: int
    page_size: int
