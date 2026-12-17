from abc import ABC, abstractmethod

GROUNDING_FALLBACK_ANSWER = (
    "I do not have enough grounded evidence in the school policy documents "
    "to answer that question."
)


class LLMProvider(ABC):
    @abstractmethod
    def answer(
        self,
        question: str,
        context_chunks: list[dict],
    ) -> tuple[str, dict]:
        """Return an answer and provider usage metadata."""
