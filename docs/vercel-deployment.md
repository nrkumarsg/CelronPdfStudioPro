# Vercel Deployment Guide

## Frontend

1. Import the repository into Vercel.
2. Set the root directory to `apps/web`.
3. Configure the build command:

```bash
npm run build
```

4. Configure the output directory:

```text
dist
```

5. Add environment variables:
- `VITE_API_BASE_URL`
- `VITE_PRODUCT_NAME`

## Notes

- The FastAPI backend must be hosted separately and exposed over HTTPS.
- Point `VITE_API_BASE_URL` to the deployed backend origin.
