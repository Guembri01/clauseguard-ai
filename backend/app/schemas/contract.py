"""Contract schemas."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

_VALID_CONTRACT_TYPES = {"nda", "msa", "sla", "employment", "vendor", "partnership", "license", "other"}


class ContractCreate(BaseModel):
    """Metadata submitted with a contract upload."""

    title: str = Field(min_length=1, max_length=500)
    vendor_name: Optional[str] = Field(default=None, max_length=255)
    contract_type: Literal["nda", "msa", "sla", "employment", "vendor", "partnership", "license", "other"] = "other"
    effective_date: Optional[date] = None
    expiry_date: Optional[date] = None
    departments: Optional[str] = Field(default=None, max_length=500)


class ContractUpdate(BaseModel):
    """Partial update payload for a contract."""

    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    vendor_name: Optional[str] = Field(default=None, max_length=255)
    contract_type: Optional[str] = None
    effective_date: Optional[date] = None
    expiry_date: Optional[date] = None
    departments: Optional[str] = None


class ContractOut(BaseModel):
    """Full contract representation returned by the API."""

    id: uuid.UUID
    org_id: uuid.UUID
    title: str
    vendor_name: Optional[str]
    contract_type: str
    effective_date: Optional[date]
    expiry_date: Optional[date]
    status: str
    compliance_score_avg: Optional[float]
    blob_url: str
    file_size_bytes: int
    sha256_hash: str
    current_version: int
    uploaded_by: uuid.UUID
    departments: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ContractListOut(BaseModel):
    """Paginated contract list response."""

    items: List[ContractOut]
    total: int
    page: int
    page_size: int
    has_next: bool
