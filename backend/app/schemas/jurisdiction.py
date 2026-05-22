"""Jurisdiction and rule schemas."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel


class JurisdictionOut(BaseModel):
    """Jurisdiction as returned by the API."""

    id: uuid.UUID
    name: str
    code: str = ""
    region: str
    version: str
    effective_date: Optional[date]
    description: Optional[str]
    is_active: bool
    created_at: datetime
    rule_count: int = 0

    model_config = {"from_attributes": True}


class JurisdictionRuleOut(BaseModel):
    """Rule within a jurisdiction."""

    id: uuid.UUID
    jurisdiction_id: uuid.UUID
    article_ref: str
    clause_types: List[str]
    requirement_text: str
    mandatory: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class JurisdictionListOut(BaseModel):
    """List of jurisdictions."""

    items: List[JurisdictionOut]
    total: int


class JurisdictionRuleListOut(BaseModel):
    """List of rules for a jurisdiction."""

    items: List[JurisdictionRuleOut]
    jurisdiction: JurisdictionOut
    total: int
