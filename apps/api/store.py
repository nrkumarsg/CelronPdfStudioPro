import json
from pathlib import Path

from .config import get_settings
from .models import DocumentMetadata, ProcessingJob


class PersistentStore:
    def __init__(self) -> None:
        settings = get_settings()
        self.storage_dir = settings.storage_dir
        self.metadata_path = self.storage_dir / "metadata.json"
        self.documents: dict[str, DocumentMetadata] = {}
        self.jobs: dict[str, ProcessingJob] = {}
        self._load()

    def _load(self) -> None:
        if not self.metadata_path.exists():
            return

        payload = json.loads(self.metadata_path.read_text(encoding="utf-8"))
        self.documents = {
            item["id"]: DocumentMetadata.model_validate(item)
            for item in payload.get("documents", [])
        }
        self.jobs = {
            item["id"]: ProcessingJob.model_validate(item)
            for item in payload.get("jobs", [])
        }

    def save(self) -> None:
        payload = {
            "documents": [document.model_dump(mode="json") for document in self.documents.values()],
            "jobs": [job.model_dump(mode="json") for job in self.jobs.values()],
        }
        self.metadata_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


store = PersistentStore()
