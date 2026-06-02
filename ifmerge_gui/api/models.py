"""CAP API JSON 形態（GUI 端持有）。

只放 API 边界的 DTO 形状，业务用 dataclass 在 core/models.py。
"""

from typing import Any
from pydantic import BaseModel, ConfigDict


class _Base(BaseModel):
    """允许额外字段（CAP 可能加新字段而不破坏 GUI）。"""
    model_config = ConfigDict(extra='allow', populate_by_name=True)


class JobDto(_Base):
    id: str
    type: str           # "ANALYSIS" / "MERGE"
    status: str         # "PENDING" / "RUNNING" / "SUCCEEDED" / "FAILED"
    progress: int = 0
    phase: str | None = None
    createdAt: str | None = None
    startedAt: str | None = None
    completedAt: str | None = None
    error: dict | None = None


class AnalysisResultDto(_Base):
    jobId: str
    status: str
    fileName: str | None = None
    result: dict[str, Any] | None = None   # {documentNumber, ifName, dataSheets[], records[], totalRecords}


class MergeResultDto(_Base):
    jobId: str
    status: str
    summary: dict[str, Any] | None = None
    groups: list[dict[str, Any]] = []
    similarityMatrices: list[dict[str, Any]] = []


class ErrorResponseDto(_Base):
    code: str
    message: str
    occurredAt: str | None = None
