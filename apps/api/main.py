from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse

from .config import get_settings
from .models import (
    AIChatRequest,
    AIChatResponse,
    AIIndexRequest,
    ConversionJobRequest,
    DocumentMetadata,
    DocumentOperationRequest,
    OCRJobRequest,
    ProcessingJob,
    SyncConnection,
    SyncJobRequest,
)
from .services.ai_service import AIService
from .services.document_service import DocumentService
from .services.job_service import JobService
from .services.sync_service import SyncService

settings = get_settings()
app = FastAPI(
    title="CELRON PDF Studio Pro API",
    version="0.1.0",
    description="Backend services for CELRON PDF Studio Pro",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

document_service = DocumentService()
job_service = JobService()
ai_service = AIService()
sync_service = SyncService()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "product": "CELRON PDF Studio Pro"}


@app.get("/documents", response_model=list[DocumentMetadata])
def list_documents() -> list[DocumentMetadata]:
    return document_service.list_documents()


@app.post("/documents", response_model=DocumentMetadata)
async def upload_document(file: UploadFile = File(...)) -> DocumentMetadata:
    return await document_service.create_document(file)


@app.get("/documents/{document_id}", response_model=DocumentMetadata)
def get_document(document_id: str) -> DocumentMetadata:
    try:
        return document_service.get_document(document_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Document not found") from exc


@app.get("/documents/{document_id}/file")
def get_document_file(document_id: str) -> FileResponse:
    try:
        document = document_service.get_document(document_id)
        path = document_service.get_document_path(document_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Document not found") from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Document file not found") from exc

    return FileResponse(path=path, media_type="application/pdf", filename=document.file_name)


@app.post("/documents/{document_id}/operations", response_model=ProcessingJob)
def queue_document_operation(document_id: str, request: DocumentOperationRequest) -> ProcessingJob:
    try:
        document_service.get_document(document_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Document not found") from exc
    return document_service.queue_operation(document_id, request)


@app.post("/ocr/jobs", response_model=ProcessingJob)
def create_ocr_job(request: OCRJobRequest) -> ProcessingJob:
    return job_service.create_ocr_job(request)


@app.post("/conversion/jobs", response_model=ProcessingJob)
def create_conversion_job(request: ConversionJobRequest) -> ProcessingJob:
    return job_service.create_conversion_job(request)


@app.post("/sync/providers/google/connect", response_model=SyncConnection)
def connect_google_drive() -> SyncConnection:
    return sync_service.connect_google()


@app.get("/auth/google/callback")
def complete_google_auth(
    code: str = Query(...),
    state: str = Query(...),
) -> HTMLResponse:
    try:
        sync_service.complete_google_oauth(code, state)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return HTMLResponse(
        "<html><body style='font-family:sans-serif;padding:24px;'><h2>Google Drive connected.</h2><p>You can close this window and return to CELRON PDF Studio Pro.</p></body></html>"
    )


@app.post("/sync/providers/dropbox/connect", response_model=SyncConnection)
def connect_dropbox() -> SyncConnection:
    return sync_service.connect_dropbox()


@app.post("/sync/jobs", response_model=ProcessingJob)
def create_sync_job(request: SyncJobRequest) -> ProcessingJob:
    return sync_service.create_sync_job(request)


@app.post("/ai/index", response_model=ProcessingJob)
def queue_ai_index(request: AIIndexRequest) -> ProcessingJob:
    return ai_service.queue_index(request)


@app.post("/ai/chat", response_model=AIChatResponse)
def chat_with_document(request: AIChatRequest) -> AIChatResponse:
    return ai_service.chat(request)
