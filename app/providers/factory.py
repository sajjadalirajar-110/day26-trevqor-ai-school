from app.config import Settings
from app.providers.base import LLMProvider
from app.providers.offline import OfflineProvider
from app.providers.openai_provider import OpenAIProvider


def create_provider(settings: Settings) -> LLMProvider:
    provider_name = settings.llm_provider.lower()
    if provider_name == "offline":
        return OfflineProvider(min_score=settings.rag_min_score)
    if provider_name == "openai":
        return OpenAIProvider(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            base_url=settings.llm_base_url,
            timeout_seconds=settings.llm_timeout_seconds,
        )
    raise ValueError(f"Unsupported LLM_PROVIDER: {provider_name}")
