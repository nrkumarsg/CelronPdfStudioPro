from ..config import get_settings


class OpenAIProviderAdapter:
    def __init__(self) -> None:
        self.settings = get_settings()

    def is_configured(self) -> bool:
        return bool(self.settings.openai_api_key)

    def summary(self) -> dict[str, str]:
        return {
            "provider": "openai",
            "model": self.settings.openai_model,
            "configured": str(self.is_configured()).lower(),
        }
