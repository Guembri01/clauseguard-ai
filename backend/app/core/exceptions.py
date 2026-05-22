"""Custom HTTP exceptions and global exception handler."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse


class ClauseGuardException(HTTPException):
    """Base application exception with structured error payload."""

    def __init__(
        self,
        status_code: int,
        error_code: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(status_code=status_code, detail=message)
        self.error_code = error_code
        self.message = message
        self.details = details or {}


class NotFoundError(ClauseGuardException):
    """Resource not found."""

    def __init__(self, resource: str, resource_id: str = "") -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="RESOURCE_NOT_FOUND",
            message=f"{resource} not found" + (f": {resource_id}" if resource_id else ""),
        )


class UnauthorizedError(ClauseGuardException):
    """Authentication required or token invalid."""

    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="UNAUTHORIZED",
            message=message,
        )


class ForbiddenError(ClauseGuardException):
    """Insufficient permissions."""

    def __init__(self, message: str = "Insufficient permissions") -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN",
            message=message,
        )


class QuotaExceededError(ClauseGuardException):
    """Organization contract quota exceeded."""

    def __init__(self, current: int, limit: int) -> None:
        super().__init__(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            error_code="QUOTA_EXCEEDED",
            message=f"Contract quota exceeded ({current}/{limit})",
            details={"current": current, "limit": limit},
        )


class JurisdictionNotLicensedError(ClauseGuardException):
    """Jurisdiction not licensed for this organization."""

    def __init__(self, jurisdiction_name: str) -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="JURISDICTION_NOT_LICENSED",
            message=f"Jurisdiction '{jurisdiction_name}' is not licensed for your organization",
        )


class OCRProcessingError(ClauseGuardException):
    """Error during OCR or document processing."""

    def __init__(self, message: str) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="OCR_PROCESSING_ERROR",
            message=message,
        )


class ValidationError(ClauseGuardException):
    """Input validation failure."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="VALIDATION_ERROR",
            message=message,
            details=details,
        )


class ConflictError(ClauseGuardException):
    """Resource conflict (e.g., duplicate email)."""

    def __init__(self, message: str) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            error_code="CONFLICT",
            message=message,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers on the FastAPI app.

    Args:
        app: The FastAPI application instance.
    """

    @app.exception_handler(ClauseGuardException)
    async def clauseguard_exception_handler(
        request: Request, exc: ClauseGuardException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request, exc: HTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "HTTP_ERROR",
                "message": str(exc.detail),
                "details": {},
            },
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        import logging
        logger = logging.getLogger(__name__)
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred",
                "details": {},
            },
        )
