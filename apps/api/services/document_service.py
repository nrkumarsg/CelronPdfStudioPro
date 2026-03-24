from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import fitz
from fastapi import UploadFile

from ..config import get_settings
from ..models import DocumentMetadata, DocumentOperationRequest, ProcessingJob
from ..store import store


class DocumentService:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def create_document(self, upload: UploadFile) -> DocumentMetadata:
        file_name = upload.filename or "uploaded.pdf"
        content = await upload.read()
        return self.create_document_from_bytes(content, file_name)

    def create_document_from_bytes(self, content: bytes, file_name: str) -> DocumentMetadata:
        document_id = f"doc-{uuid4().hex[:8]}"
        safe_name = Path(file_name).name or "uploaded.pdf"
        destination = self.settings.storage_dir / "uploads" / f"{document_id}-{safe_name}"
        destination.write_bytes(content)
        metadata = self._build_metadata(document_id, safe_name, destination)
        store.documents[document_id] = metadata
        store.save()
        return metadata

    def list_documents(self) -> list[DocumentMetadata]:
        return sorted(store.documents.values(), key=lambda document: document.updated_at, reverse=True)

    def get_document(self, document_id: str) -> DocumentMetadata:
        return store.documents[document_id]

    def get_document_path(self, document_id: str) -> Path:
        document = self.get_document(document_id)
        path = Path(document.storage_path)
        if not path.exists():
            raise FileNotFoundError(path)
        return path

    def get_document_text(self, document_id: str) -> list[str]:
        path = self.get_document_path(document_id)
        with fitz.open(path) as pdf_document:
            return [page.get_text("text").strip() for page in pdf_document]

    def queue_operation(self, document_id: str, request: DocumentOperationRequest) -> ProcessingJob:
        source_document = self.get_document(document_id)
        source_path = self.get_document_path(document_id)

        try:
            result = self._perform_operation(source_document, source_path, request)
            status = "completed"
            result_document_id = result.id if result else document_id
            message = self._build_operation_message(request.operation, source_document.file_name, result)
        except Exception as exc:
            status = "failed"
            result_document_id = document_id
            message = f"{request.operation.title()} failed: {exc}"

        job = ProcessingJob(
            id=f"job-{uuid4().hex[:10]}",
            type="operation",
            status=status,
            message=message,
            created_at=datetime.now(timezone.utc),
            document_id=result_document_id,
        )
        store.jobs[job.id] = job
        store.save()
        return job

    def _perform_operation(
        self,
        source_document: DocumentMetadata,
        source_path: Path,
        request: DocumentOperationRequest,
    ) -> DocumentMetadata | None:
        operation = request.operation

        if operation == "merge":
            merge_document_id = str(request.annotation_payload.get("merge_document_id", "")).strip()
            if not merge_document_id:
                raise ValueError("merge_document_id is required")
            other_document = self.get_document(merge_document_id)
            other_path = self.get_document_path(merge_document_id)
            with fitz.open(source_path) as first_pdf, fitz.open(other_path) as second_pdf:
                merged = fitz.open()
                merged.insert_pdf(first_pdf)
                merged.insert_pdf(second_pdf)
                file_name = f"Merged-{Path(source_document.file_name).stem}-{Path(other_document.file_name).stem}.pdf"
                return self._save_pdf_document(merged, file_name)

        with fitz.open(source_path) as pdf_document:
            if operation == "extract":
                pages = self._normalize_page_numbers(request.page_numbers, pdf_document.page_count)
                extracted = fitz.open()
                for page_number in pages:
                    extracted.insert_pdf(pdf_document, from_page=page_number - 1, to_page=page_number - 1)
                file_name = f"Extracted-{source_document.file_name}"
                return self._save_pdf_document(extracted, file_name)

            if operation == "delete":
                pages_to_remove = set(self._normalize_page_numbers(request.page_numbers, pdf_document.page_count))
                remaining_pages = [index + 1 for index in range(pdf_document.page_count) if index + 1 not in pages_to_remove]
                if not remaining_pages:
                    raise ValueError("delete would remove every page")
                reduced = fitz.open()
                for page_number in remaining_pages:
                    reduced.insert_pdf(pdf_document, from_page=page_number - 1, to_page=page_number - 1)
                file_name = f"Deleted-Pages-{source_document.file_name}"
                return self._save_pdf_document(reduced, file_name)

            if operation == "rotate":
                pages = request.page_numbers or list(range(1, pdf_document.page_count + 1))
                pages = self._normalize_page_numbers(pages, pdf_document.page_count)
                degrees = int(request.annotation_payload.get("degrees", 90))
                for page_number in pages:
                    page = pdf_document[page_number - 1]
                    page.set_rotation((page.rotation + degrees) % 360)
                file_name = f"Rotated-{source_document.file_name}"
                return self._save_pdf_document(pdf_document, file_name)

            if operation == "reorder":
                order = self._normalize_page_numbers(request.page_numbers, pdf_document.page_count)
                if len(order) != pdf_document.page_count:
                    raise ValueError("reorder requires every page exactly once")
                reordered = fitz.open()
                for page_number in order:
                    reordered.insert_pdf(pdf_document, from_page=page_number - 1, to_page=page_number - 1)
                file_name = f"Reordered-{source_document.file_name}"
                return self._save_pdf_document(reordered, file_name)

            if operation == "split":
                ranges = request.annotation_payload.get("ranges")
                if not isinstance(ranges, list) or not ranges:
                    raise ValueError("split requires ranges like [[1,3],[4,6]]")

                created_ids: list[str] = []
                for index, page_range in enumerate(ranges, start=1):
                    if not isinstance(page_range, list) or len(page_range) != 2:
                        raise ValueError("each split range must contain [start, end]")
                    start_page = int(page_range[0])
                    end_page = int(page_range[1])
                    if start_page < 1 or end_page > pdf_document.page_count or start_page > end_page:
                        raise ValueError("invalid split range")
                    chunk = fitz.open()
                    chunk.insert_pdf(pdf_document, from_page=start_page - 1, to_page=end_page - 1)
                    file_name = f"Split-{index}-{source_document.file_name}"
                    created_document = self._save_pdf_document(chunk, file_name)
                    created_ids.append(created_document.id)

                return self.get_document(created_ids[0])

            raise ValueError(f"Unsupported operation: {operation}")

    def _save_pdf_document(self, pdf_document: fitz.Document, file_name: str) -> DocumentMetadata:
        content = pdf_document.tobytes()
        pdf_document.close()
        return self.create_document_from_bytes(content, file_name)

    def _build_metadata(self, document_id: str, file_name: str, destination: Path) -> DocumentMetadata:
        page_count = 1
        try:
            with fitz.open(destination) as pdf_document:
                page_count = pdf_document.page_count
        except Exception:
            page_count = 1

        return DocumentMetadata(
            id=document_id,
            file_name=file_name,
            status="ready",
            page_count=page_count,
            updated_at=datetime.now(timezone.utc),
            storage_path=str(destination),
        )

    def _normalize_page_numbers(self, page_numbers: list[int], max_page: int) -> list[int]:
        if not page_numbers:
            raise ValueError("page_numbers cannot be empty")

        normalized = [int(page_number) for page_number in page_numbers]
        if any(page_number < 1 or page_number > max_page for page_number in normalized):
            raise ValueError(f"page numbers must be between 1 and {max_page}")
        return normalized

    def _build_operation_message(
        self,
        operation: str,
        source_name: str,
        result: DocumentMetadata | None,
    ) -> str:
        if operation == "split" and result is not None:
            return f"Split complete for {source_name}. New split files were created."
        if result is None:
            return f"{operation.title()} complete for {source_name}."
        return f"{operation.title()} complete. Created {result.file_name}."
