"""Analysis run and compliance gap schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class StartAnalysisRequest(BaseModel):
    """Request to initiate a new compliance analysis."""

    jurisdiction_ids: List[uuid.UUID] = Field(min_length=1)


class AnalysisRunOut(BaseModel):
    """Analysis run representation."""

    id: uuid.UUID
    contract_id: uuid.UUID
    initiated_by: uuid.UUID
    jurisdictions: Any
    jurisdiction_names: List[str] = []
    status: str
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    rule_version_snapshot: Dict[str, Any]
    error_message: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class ComplianceGapOut(BaseModel):
    """Compliance gap as returned by the API."""

    id: uuid.UUID
    analysis_run_id: uuid.UUID
    clause_id: Optional[uuid.UUID]
    jurisdiction_id: uuid.UUID
    jurisdiction_name: Optional[str] = None
    rule_id: uuid.UUID
    gap_type: str
    title: Optional[str] = None
    risk_level: str
    gpt_explanation: str
    original_text: Optional[str] = None
    redline_suggestion: Optional[str]
    status: str
    reviewed_by: Optional[uuid.UUID]
    reviewed_at: Optional[datetime]
    attorney_note: Optional[str]
    # AI-side enrichment (Sprint 1 redesign)
    confidence: Optional[float] = None
    estimated_exposure_usd: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class GapUpdateRequest(BaseModel):
    """Payload to accept/reject/annotate a gap."""

    status: Optional[str] = None  # accepted | rejected | remediated | deferred
    attorney_note: Optional[str] = Field(default=None, max_length=5000)


class GapListOut(BaseModel):
    """Paginated gap list."""

    items: List[ComplianceGapOut]
    total: int
    page: int
    page_size: int
    has_next: bool
