# Author: Amol Navgire
"""Standardized API response envelopes."""

from __future__ import annotations

from typing import Generic, TypeVar, Optional, Any
from pydantic import BaseModel, ConfigDict
from datetime import datetime
from uuid import UUID

T = TypeVar("T")


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int
    has_next: bool
    has_prev: bool


class APIResponse(BaseModel, Generic[T]):
    model_config = ConfigDict(from_attributes=True)

    success: bool
    data: Optional[T] = None
    error: Optional[str] = None
    message: Optional[str] = None
    meta: Optional[dict] = None
    timestamp: datetime = None

    def __init__(self, **data: Any):
        if "timestamp" not in data:
            data["timestamp"] = datetime.now()
        super().__init__(**data)


class PaginatedResponse(BaseModel, Generic[T]):
    model_config = ConfigDict(from_attributes=True)

    success: bool = True
    items: list[T]
    pagination: PaginationMeta
    timestamp: datetime = None

    def __init__(self, **data: Any):
        if "timestamp" not in data:
            data["timestamp"] = datetime.now()
        super().__init__(**data)


class ErrorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    success: bool = False
    error: str
    detail: Optional[str] = None
    timestamp: datetime = None

    def __init__(self, **data: Any):
        if "timestamp" not in data:
            data["timestamp"] = datetime.now()
        super().__init__(**data)


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    version: str = "0.1.0"
    timestamp: datetime = None

    def __init__(self, **data: Any):
        if "timestamp" not in data:
            data["timestamp"] = datetime.now()
        super().__init__(**data)