"""Contract query (text and voice) schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TextQueryRequest(BaseModel):
    """Text-based query against a contract."""

    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)


class CitationOut(BaseModel):
    """Reference to a specific clause used in a RAG answer."""

    clause_id: uuid.UUID
    clause_type: str
    excerpt: str
    page_number: Optional[int]
    relevance_score: float


class QueryAnswerOut(BaseModel):
    """RAG answer with source citations."""

    answer: str
    citations: List[CitationOut]
    query: str
    transcription: Optional[str] = None  # Set for voice queries
    voice_query_id: Optional[uuid.UUID] = None


class VoiceQueryHistoryItem(BaseModel):
    """Single historical voice query entry."""

    id: uuid.UUID
    transcription: Optional[str]
    answer: Optional[str]
    citations: Any
    created_at: datetime

    model_config = {"from_attributes": True}


class VoiceQueryHistoryOut(BaseModel):
    """List of voice query history items."""

    items: List[VoiceQueryHistoryItem]
    total: int
