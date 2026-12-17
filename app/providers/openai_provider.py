from typing import Any

import httpx

from app.providers.base import LLMProvider


class ProviderConfigurationError(RuntimeError):
    pass


class OpenAIProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str,
        timeout_seconds: float,
    ) -> None:
        if not api_key:
            raise ProviderConfigurationError(
                "LLM_API_KEY is required when LLM_PROVIDER=openai"
            )
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def answer(
        self,
        question: str,
        context_chunks: list[dict],
    ) -> tuple[str, dict]:
        context = "\n\n".join(
            f"Source: {chunk['source']}\n{chunk['text']}"
            for chunk in context_chunks
        )
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Answer the user's question using only the provided "
                            "context. If the context is insufficient, say so."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Context:\n{context}\n\nQuestion:\n{question}",
                    },
                ],
                "temperature": 0,
            },
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        data: dict[str, Any] = response.json()
        answer = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return answer, usage
