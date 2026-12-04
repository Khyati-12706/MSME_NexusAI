"""Shared response schemas."""

from typing import Any
from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Standard error payload returned by all endpoints."""

    success: bool = False
    error_code: str
    message: str
    details: Any = None


class StatusMessageResponse(BaseModel):
    """Simple confirmation payload."""

    success: bool = True
    message: str

