# Vercel Deployment Guide

## Current Frontend Deployment

This repo is deployed to Vercel from the repository root using `vercel.json`.

Configured values:

- Install command: `npm install`
- Build command: `npm run build:web`
- Output directory: `apps/web/dist`

## Required Vercel Environment Variables

Set these in the Vercel project:

- `VITE_API_BASE_URL=https://YOUR-BACKEND-URL`
- `VITE_PRODUCT_NAME=CELRON PDF Studio Pro`

## Important Notes

- The FastAPI backend must be hosted separately and exposed over HTTPS.
- The current live frontend will only support uploads, PDF actions, AI, and Google Drive sync after `VITE_API_BASE_URL` points to the deployed backend.
- After changing Vercel environment variables, redeploy the frontend.
