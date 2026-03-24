# Architecture Notes

## Core Shape

- `apps/web` handles the editor UI, help flows, and AI sidebar
- `apps/api` owns document processing, OCR, conversion, sync, and AI orchestration
- `apps/desktop` wraps the web experience and exposes desktop-safe capabilities
- `packages/shared` stores branding and frontend-facing contracts

## Processing Pipeline

1. Upload or import a document
2. Persist metadata and storage path
3. Trigger a document operation, OCR job, conversion job, sync job, or AI indexing job
4. Return job metadata to the client
5. Update status for polling or later websocket support

## Sync Model

- Provider adapters isolate Google Drive and Dropbox specifics
- Sync jobs represent manual or auto sync attempts
- Offline queue items persist pending actions for retry

## AI Flow

1. Extract text from PDF or OCR output
2. Chunk content into page-aware segments
3. Create embeddings with the configured provider
4. Store vectors in Chroma or FAISS through a vector adapter
5. Answer chat prompts with citations back to page references
