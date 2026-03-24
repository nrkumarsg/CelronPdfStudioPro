# Electron Packaging Guide

## Development

1. Run the frontend dev server.
2. Set `ELECTRON_RENDERER_URL` if needed.
3. Start Electron:

```bash
npm run dev --workspace @celron/desktop
```

## Packaging Direction

- Add `electron-builder` or `electron-forge`
- Package the compiled frontend from `apps/web/dist`
- Keep desktop-only filesystem actions behind the preload bridge

## Windows Installer Naming

- App Name: CELRON PDF Studio Pro
- Publisher: CEL-RON TRADEMARKS
