from datetime import datetime, timezone
from uuid import uuid4

from ..models import ConversionJobRequest, OCRJobRequest, ProcessingJob, SyncJobRequest
from ..store import store


class JobService:
    def create_ocr_job(self, request: OCRJobRequest) -> ProcessingJob:
        job = ProcessingJob(
            id=f"job-{uuid4().hex[:10]}",
            type="ocr",
            status="queued",
            message=f"OCR queued for {request.document_id} using language {request.language}",
            created_at=datetime.now(timezone.utc),
            document_id=request.document_id,
        )
        store.jobs[job.id] = job
        store.save()
        return job

    def create_conversion_job(self, request: ConversionJobRequest) -> ProcessingJob:
        job = ProcessingJob(
            id=f"job-{uuid4().hex[:10]}",
            type="conversion",
            status="queued",
            message=f"Conversion to {request.target_format} queued for {request.document_id}",
            created_at=datetime.now(timezone.utc),
            document_id=request.document_id,
        )
        store.jobs[job.id] = job
        store.save()
        return job

    def create_sync_job(self, request: SyncJobRequest) -> ProcessingJob:
        mode = "auto sync" if request.auto_sync else "manual sync"
        job = ProcessingJob(
            id=f"job-{uuid4().hex[:10]}",
            type="sync",
            status="queued",
            message=f"{mode.title()} queued for provider {request.provider}",
            created_at=datetime.now(timezone.utc),
            document_id=request.document_id,
        )
        store.jobs[job.id] = job
        store.save()
        return job
