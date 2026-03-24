# Backend Deployment Guide

## Recommended Targets

- Render
- Railway
- Fly.io
- Self-hosted Docker or VM

## Required Environment Variables

- `API_HOST`
- `API_PORT`
- `API_CORS_ORIGINS`
- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `STORAGE_DIR`
- `VECTOR_DB_PROVIDER`
- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `DROPBOX_APP_KEY`
- `DROPBOX_APP_SECRET`

## Run Command

```bash
uvicorn apps.api.main:app --host 0.0.0.0 --port 8000 --app-dir .
```

## Production Notes

- Mount persistent storage for uploaded files and generated assets.
- Add a background worker when OCR, conversion, and indexing move beyond in-process jobs.
- Protect OAuth redirect URLs per deployed origin.
