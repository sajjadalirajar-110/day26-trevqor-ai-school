from app.providers.base import GROUNDING_FALLBACK_ANSWER, LLMProvider

FALLBACK_ANSWER = GROUNDING_FALLBACK_ANSWER


class OfflineProvider(LLMProvider):
    def __init__(self, min_score: float = 0.12) -> None:
        self.min_score = min_score

    def answer(
        self,
        question: str,
        context_chunks: list[dict],
    ) -> tuple[str, dict]:
        del question
        if not context_chunks or context_chunks[0]["score"] < self.min_score:
            return FALLBACK_ANSWER, {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            }
        top = context_chunks[0]
        return (
            f"Based on {top['source']}: {top['text']}",
            {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
        )
