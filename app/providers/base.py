from abc import ABC, abstractmethod


class LLMProvider(ABC):
    @abstractmethod
    def answer(
        self,
        question: str,
        context_chunks: list[dict],
    ) -> tuple[str, dict]:
        """Return an answer and provider usage metadata."""
