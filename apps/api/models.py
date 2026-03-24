from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


DocumentStatus = Literal["ready", "processing", "error"]
JobStatus = Literal["queued", "running", "completed", "failed"]
OperationType = Literal[
    "merge",
    "split",
    "extract",
    "reorder",
    "rotate",
    "delete",
    "annotate",
    "security",
]
SyncProvider = Literal["google-drive", "dropbox"]


class DocumentMetadata(BaseModel):
    id: str
    file_name: str
    status: DocumentStatus
    page_count: int
    updated_at: datetime
    storage_path: str


class DocumentOperationRequest(BaseModel):
    operation: OperationType
    page_numbers: list[int] = Field(default_factory=list)
    annotation_payload: dict = Field(default_factory=dict)
    security_payload: dict = Field(default_factory=dict)


class ProcessingJob(BaseModel):
    id: str
    type: Literal["operation", "ocr", "conversion", "sync", "ai-index"]
    status: JobStatus
    message: str
    created_at: datetime
    document_id: str | None = None


class OCRJobRequest(BaseModel):
    document_id: str
    language: str = "eng"
    searchable_pdf: bool = True


class ConversionJobRequest(BaseModel):
    document_id: str
    target_format: Literal["word", "excel", "images", "pdf"]
    options: dict = Field(default_factory=dict)


class SyncConnection(BaseModel):
    provider: SyncProvider
    connected: bool
    message: str
    auth_url: str | None = None


class SyncJobRequest(BaseModel):
    provider: SyncProvider
    document_id: str | None = None
    auto_sync: bool = False


class CitationPageReference(BaseModel):
    page: int
    snippet: str | None = None
    bounds: tuple[float, float, float, float] | None = None


class Citation(BaseModel):
    label: str
    page_reference: CitationPageReference


class AIIndexRequest(BaseModel):
    document_id: str
    chunk_size: int = 900
    overlap: int = 120


class AIChatRequest(BaseModel):
    document_id: str | None = None
    prompt: str


class AIChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
