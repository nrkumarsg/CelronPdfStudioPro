# CELRON PDF Studio Pro

CELRON PDF Studio Pro is a web-first personal PDF editor platform built for **CEL-RON TRADEMARKS**. The repository is organized as a monorepo with a React frontend, FastAPI backend, shared contracts, and an Electron desktop wrapper.

## Product Identity

- Product Name: CELRON PDF Studio Pro
- Developed by: CEL-RON TRADEMARKS
- Mobile: +65 9768 5891
- Email: sales@celron.net

## Repository Structure

```text
apps/
  api/       FastAPI backend for document, OCR, conversion, sync, and AI APIs
  desktop/   Electron shell for desktop packaging
  web/       React + Tailwind frontend
packages/
  shared/    Shared branding, API contracts, and frontend types
docs/        Deployment and architecture notes
```

## Quick Start

### Web frontend

```bash
cmd /c npm install
cmd /c npm run dev:web
```

### API backend

1. Install Python 3.11+.
2. Create a virtual environment.
3. Install backend requirements:

```bash
py -m pip install -r apps/api/requirements.txt
```

4. Start the API:

```bash
uvicorn apps.api.main:app --reload --app-dir .
```

### Electron desktop shell

```bash
cmd /c npm run dev:desktop
```

## Environment Variables

- Web: [apps/web/.env.example](/C:/CodexProjects/PDF_Editor/apps/web/.env.example)
- API: [apps/api/.env.example](/C:/CodexProjects/PDF_Editor/apps/api/.env.example)
- Desktop: [apps/desktop/.env.example](/C:/CodexProjects/PDF_Editor/apps/desktop/.env.example)

## Included Features in This Scaffold

- Branded dashboard and PDF studio layout
- Help / How to Use page
- About section with CEL-RON branding
- FastAPI route structure for documents, OCR, conversion, sync, and AI
- In-memory/starter service implementations for operations and jobs
- Desktop wrapper scaffold with preload bridge
- Deployment docs for Vercel, backend hosting, and Electron packaging

## Planned Advanced Features

The scaffold is designed for phased expansion into:
- Deep PDF editing and annotation persistence
- OCR with Tesseract
- Cloud sync with Google Drive and Dropbox
- AI chat over indexed PDF content
- Security tools including watermarking, passwords, redaction, and compression

## API Documentation

FastAPI automatically exposes OpenAPI docs when the backend is running:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Deployment Guides

- [Vercel deployment guide](/C:/CodexProjects/PDF_Editor/docs/vercel-deployment.md)
- [Backend deployment guide](/C:/CodexProjects/PDF_Editor/docs/backend-deployment.md)
- [Electron packaging guide](/C:/CodexProjects/PDF_Editor/docs/electron-packaging.md)
- [Architecture notes](/C:/CodexProjects/PDF_Editor/docs/architecture.md)
