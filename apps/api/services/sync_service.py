from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from ..config import get_settings
from ..models import ProcessingJob, SyncConnection, SyncJobRequest
from ..store import store
from .document_service import DocumentService

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_UPLOAD_ENDPOINT = "https://www.googleapis.com/upload/drive/v3/files"
GOOGLE_SCOPES = ["https://www.googleapis.com/auth/drive.file"]


class SyncService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.document_service = DocumentService()
        self.google_token_path = self.settings.storage_dir / "google_tokens.json"
        self.google_state_path = self.settings.storage_dir / "google_oauth_state.json"
        self.google_sync_map_path = self.settings.storage_dir / "google_sync_map.json"

    def connect_google(self) -> SyncConnection:
        if not self._google_credentials_configured():
            return SyncConnection(
                provider="google-drive",
                connected=False,
                message="Google Drive credentials are missing. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in apps/api/.env.",
            )

        if self._has_google_tokens():
            return SyncConnection(
                provider="google-drive",
                connected=True,
                message="Google Drive is connected. You can run Manual Sync now.",
            )

        state = secrets.token_urlsafe(24)
        self.google_state_path.write_text(json.dumps({"state": state}), encoding="utf-8")
        auth_url = self._build_google_auth_url(state)
        return SyncConnection(
            provider="google-drive",
            connected=False,
            message="Google Drive authorization is required. A sign-in window will open.",
            auth_url=auth_url,
        )

    def complete_google_oauth(self, code: str, state: str) -> None:
        self._validate_google_state(state)
        token_payload = self._exchange_google_code(code)
        self.google_token_path.write_text(json.dumps(token_payload, indent=2), encoding="utf-8")
        if self.google_state_path.exists():
            self.google_state_path.unlink()

    def connect_dropbox(self) -> SyncConnection:
        configured = bool(self.settings.dropbox_app_key and self.settings.dropbox_app_secret)
        message = "Dropbox credentials configured." if configured else "Dropbox credentials not configured yet."
        return SyncConnection(provider="dropbox", connected=False, message=message)

    def create_sync_job(self, request: SyncJobRequest) -> ProcessingJob:
        if request.provider == "google-drive":
            return self._sync_to_google_drive(request)

        job = ProcessingJob(
            id=f"job-{uuid4().hex[:10]}",
            type="sync",
            status="failed",
            message="Dropbox sync is not implemented yet.",
            created_at=datetime.now(timezone.utc),
            document_id=request.document_id,
        )
        store.jobs[job.id] = job
        store.save()
        return job

    def _sync_to_google_drive(self, request: SyncJobRequest) -> ProcessingJob:
        if not request.document_id:
            return self._record_sync_job("failed", "Select a document before running Google Drive sync.", None)

        if not self._has_google_tokens():
            return self._record_sync_job(
                "failed",
                "Google Drive is not connected yet. Click Connect Google Drive first.",
                request.document_id,
            )

        try:
            document = self.document_service.get_document(request.document_id)
            file_path = self.document_service.get_document_path(request.document_id)
            access_token = self._get_google_access_token()
            sync_map = self._read_json(self.google_sync_map_path, default={})
            existing_file_id = sync_map.get(request.document_id)

            metadata = {
                "name": document.file_name,
                "appProperties": {
                    "celronDocumentId": request.document_id,
                },
            }
            file_bytes = file_path.read_bytes()
            boundary = f"celron-{uuid4().hex}"
            payload = self._build_multipart_payload(boundary, metadata, file_bytes)

            if existing_file_id:
                upload_url = f"{GOOGLE_UPLOAD_ENDPOINT}/{existing_file_id}?uploadType=multipart&fields=id,name,webViewLink"
                method = "PATCH"
            else:
                upload_url = f"{GOOGLE_UPLOAD_ENDPOINT}?uploadType=multipart&fields=id,name,webViewLink"
                method = "POST"

            response = self._send_json_request(
                upload_url,
                method=method,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": f"multipart/related; boundary={boundary}",
                },
                data=payload,
            )
        except HTTPError as exc:
            error_body = exc.read().decode("utf-8", errors="ignore")
            return self._record_sync_job(
                "failed",
                f"Google Drive sync failed: {error_body or exc.reason}",
                request.document_id,
            )
        except Exception as exc:
            return self._record_sync_job(
                "failed",
                f"Google Drive sync failed: {exc}",
                request.document_id,
            )

        file_id = response.get("id")
        if file_id:
            sync_map[request.document_id] = file_id
            self.google_sync_map_path.write_text(json.dumps(sync_map, indent=2), encoding="utf-8")

        link = response.get("webViewLink") or response.get("id") or "the synced file"
        return self._record_sync_job(
            "completed",
            f"Google Drive sync completed for {document.file_name}. Open: {link}",
            request.document_id,
        )

    def _record_sync_job(self, status: str, message: str, document_id: str | None) -> ProcessingJob:
        job = ProcessingJob(
            id=f"job-{uuid4().hex[:10]}",
            type="sync",
            status=status,
            message=message,
            created_at=datetime.now(timezone.utc),
            document_id=document_id,
        )
        store.jobs[job.id] = job
        store.save()
        return job

    def _google_credentials_configured(self) -> bool:
        return bool(self.settings.google_client_id and self.settings.google_client_secret)

    def _build_google_auth_url(self, state: str) -> str:
        params = {
            "client_id": self.settings.google_client_id,
            "redirect_uri": self.settings.google_redirect_uri,
            "response_type": "code",
            "scope": " ".join(GOOGLE_SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        return f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}"

    def _exchange_google_code(self, code: str) -> dict:
        response = self._send_json_request(
            GOOGLE_TOKEN_ENDPOINT,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data=urlencode(
                {
                    "code": code,
                    "client_id": self.settings.google_client_id,
                    "client_secret": self.settings.google_client_secret,
                    "redirect_uri": self.settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                }
            ).encode("utf-8"),
        )
        response["created_at"] = datetime.now(timezone.utc).timestamp()
        return response

    def _get_google_access_token(self) -> str:
        token_payload = self._read_json(self.google_token_path, default={})
        access_token = str(token_payload.get("access_token", ""))
        refresh_token = str(token_payload.get("refresh_token", ""))
        expires_in = int(token_payload.get("expires_in", 0) or 0)
        created_at = float(token_payload.get("created_at", 0) or 0)
        expires_at = created_at + expires_in - 60
        now = datetime.now(timezone.utc).timestamp()

        if access_token and now < expires_at:
            return access_token

        if not refresh_token:
            raise ValueError("Google refresh token is missing. Reconnect Google Drive.")

        refreshed = self._send_json_request(
            GOOGLE_TOKEN_ENDPOINT,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data=urlencode(
                {
                    "client_id": self.settings.google_client_id,
                    "client_secret": self.settings.google_client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                }
            ).encode("utf-8"),
        )
        refreshed["refresh_token"] = refreshed.get("refresh_token") or refresh_token
        refreshed["created_at"] = datetime.now(timezone.utc).timestamp()
        self.google_token_path.write_text(json.dumps(refreshed, indent=2), encoding="utf-8")
        return str(refreshed["access_token"])

    def _validate_google_state(self, state: str) -> None:
        saved = self._read_json(self.google_state_path, default={})
        expected = str(saved.get("state", ""))
        if not expected or state != expected:
            raise ValueError("Invalid Google OAuth state.")

    def _has_google_tokens(self) -> bool:
        token_payload = self._read_json(self.google_token_path, default={})
        return bool(token_payload.get("access_token") or token_payload.get("refresh_token"))

    def _build_multipart_payload(self, boundary: str, metadata: dict, file_bytes: bytes) -> bytes:
        head = (
            f"--{boundary}\r\n"
            "Content-Type: application/json; charset=UTF-8\r\n\r\n"
            f"{json.dumps(metadata)}\r\n"
            f"--{boundary}\r\n"
            "Content-Type: application/pdf\r\n\r\n"
        ).encode("utf-8")
        tail = f"\r\n--{boundary}--\r\n".encode("utf-8")
        return head + file_bytes + tail

    def _read_json(self, path: Path, default: dict | list) -> dict | list:
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8"))

    def _send_json_request(self, url: str, method: str, headers: dict[str, str], data: bytes) -> dict:
        request = Request(url, data=data, headers=headers, method=method)
        with urlopen(request) as response:
            body = response.read().decode("utf-8")
        return json.loads(body)
