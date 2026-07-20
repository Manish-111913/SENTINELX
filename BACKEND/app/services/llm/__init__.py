from app.config import get_settings
from app.services.llm.anthropic_client import AnthropicClient
from app.services.llm.base import LLMClient
from app.services.llm.ollama_client import OllamaClient
from app.services.llm.openai_client import OpenAIClient

_PROVIDERS = {
    "ollama": OllamaClient,
    "anthropic": AnthropicClient,
    "openai": OpenAIClient,
}


def get_llm_client() -> LLMClient:
    settings = get_settings()
    client_cls = _PROVIDERS.get(settings.LLM_PROVIDER)
    if client_cls is None:
        raise ValueError(f"Unknown LLM_PROVIDER: {settings.LLM_PROVIDER}")
    return client_cls()
