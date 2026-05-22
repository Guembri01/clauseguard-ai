from __future__ import annotations
"""Database type compatibility shim.

Provides JSONB and UUID types that work on both PostgreSQL (production)
and SQLite (testing).  Import from this module instead of importing
directly from sqlalchemy.dialects.postgresql.

Usage in models:
    from app.compat_types import JSONB, UUID
    # Then use exactly as before, e.g.:
    #   mapped_column(UUID(as_uuid=True), ...)
    #   mapped_column(JSONB, ...)
"""


import uuid as _uuid

from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator, CHAR
from sqlalchemy.dialects.postgresql import UUID as PG_UUID


class UUID(TypeDecorator):
    """Platform-independent UUID type.

    Uses native PostgreSQL UUID type on PostgreSQL, CHAR(36) on SQLite.
    The ``as_uuid`` kwarg is accepted for API compatibility.
    """

    impl = CHAR
    cache_ok = True

    def __init__(self, as_uuid: bool = True, **kwargs):  # noqa: ARG002
        super().__init__(36, **kwargs)

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        if dialect.name == "postgresql":
            if isinstance(value, _uuid.UUID):
                return value
            return _uuid.UUID(str(value))
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        if not isinstance(value, _uuid.UUID):
            try:
                value = _uuid.UUID(str(value))
            except (ValueError, AttributeError):
                pass
        return value


# Use JSON as a JSONB replacement — fully compatible with SQLite and PostgreSQL.
JSONB = JSON

