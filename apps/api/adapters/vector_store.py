from ..config import get_settings


class VectorStoreAdapter:
    def __init__(self) -> None:
        self.settings = get_settings()

    def info(self) -> dict[str, str]:
        return {
            "provider": self.settings.vector_db_provider,
            "status": "starter",
        }
