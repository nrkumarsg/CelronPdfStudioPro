# Backend Deployment Guide

## Recommended Choice

Use Render or Railway for the FastAPI backend, then point the Vercel frontend to that public API URL.

## Files Added For Hosting

- `render.yaml`
- `railway.json`
- `Procfile`

These let the backend start with:

```bash
uvicorn apps.api.main:app --host 0.0.0.0 --port $PORT --app-dir .
```

The backend config also now accepts the platform-provided `PORT` environment variable automatically.

## Required Environment Variables

Set these on your backend host:

- `API_HOST=0.0.0.0`
- `STORAGE_DIR=apps/api/storage`
- `VECTOR_DB_PROVIDER=chroma`
- `API_CORS_ORIGINS=https://celronpricescanner.vercel.app,https://web-qq3s83jti-nrkumarsg-8879s-projects.vercel.app,http://localhost:5173`
- `GOOGLE_CLIENT_ID=<your Google OAuth client id>`
- `GOOGLE_CLIENT_SECRET=<your Google OAuth client secret>`
- `GOOGLE_REDIRECT_URI=https://YOUR-BACKEND-URL/auth/google/callback`

Optional:

- `OPENAI_API_KEY=<optional>`
- `OPENAI_MODEL=gpt-4.1-mini`
- `DROPBOX_APP_KEY=<optional>`
- `DROPBOX_APP_SECRET=<optional>`

## Render Setup

1. Open Render.
2. Create a new `Web Service` from your GitHub repo.
3. Use the repo root as the project root.
4. Render should detect `render.yaml` automatically.
5. Add the environment variables listed above.
6. Add a persistent disk if you want uploaded PDFs and OAuth tokens to survive redeploys.

Important:
- Without persistent disk storage, uploaded files and Google tokens may be lost on redeploy or restart.

## Railway Setup

1. Open Railway.
2. Create a new project from your GitHub repo.
3. Use the repo root.
4. Railway should detect `railway.json`.
5. Add the same environment variables listed above.
6. Add a volume if you want file uploads and token files to persist.

## After Backend Deploys

Suppose your backend is deployed at:

```text
https://celron-pdf-api.onrender.com
```

Then do these updates:

1. In Google Cloud Console, add this redirect URI to your OAuth client:

```text
https://celron-pdf-api.onrender.com/auth/google/callback
```

2. Update backend env:

```text
GOOGLE_REDIRECT_URI=https://celron-pdf-api.onrender.com/auth/google/callback
```

3. In Vercel, set:

```text
VITE_API_BASE_URL=https://celron-pdf-api.onrender.com
```

4. Redeploy the Vercel frontend.

## Verify The Hosted Backend

Check these URLs after deploy:

- `https://YOUR-BACKEND-URL/health`
- `https://YOUR-BACKEND-URL/docs`

You should see:

- `/health` returning a JSON status
- `/docs` opening FastAPI Swagger UI

## Production Notes

- This backend currently stores uploads and OAuth tokens on disk.
- For long-term production, move metadata and file storage to durable services such as Postgres plus object storage.
- OCR still depends on system Tesseract if you want scanned PDF support.
