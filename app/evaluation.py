from dataclasses import dataclass

from app.config import Settings
from app.services import RAGProvider

EVALUATION_PAIRS = [
    ("How are absences recorded?", "attendance-policy.md"),
    ("How should teachers handle student work?", "academic-integrity.md"),
    ("How should student data be protected?", "data-security.md"),
    ("How is remote work handled?", "remote-work.md"),
]


@dataclass(frozen=True)
class EvaluationReport:
    retrieval_hit_rate_at_k: float
    grounding_pass_rate: float
    retrieval_hits: int
    grounding_passes: int
    total_cases: int


def evaluate() -> EvaluationReport:
    settings = Settings()
    rag = RAGProvider(settings)
    retrieval_hits = 0
    grounding_passes = 0
    for question, expected_source in EVALUATION_PAIRS:
        results = rag.retrieve(question, top_k=settings.rag_top_k)
        retrieval_hit = any(
            result["source"] == expected_source for result in results
        )
        if retrieval_hit:
            retrieval_hits += 1

        answer = rag.ask(question)
        cited_sources = {source["source"] for source in answer.sources}
        if answer.answer.strip() and expected_source in cited_sources:
            grounding_passes += 1

    total_cases = len(EVALUATION_PAIRS)
    return EvaluationReport(
        retrieval_hit_rate_at_k=retrieval_hits / total_cases,
        grounding_pass_rate=grounding_passes / total_cases,
        retrieval_hits=retrieval_hits,
        grounding_passes=grounding_passes,
        total_cases=total_cases,
    )


def run_evaluation() -> float:
    return evaluate().retrieval_hit_rate_at_k


def main() -> None:
    report = evaluate()
    top_k = Settings().rag_top_k
    print(
        f"RAG hit rate@{top_k}: {report.retrieval_hit_rate_at_k:.3f} "
        f"({report.retrieval_hits}/{report.total_cases})"
    )
    print(
        "Grounding/citation pass rate: "
        f"{report.grounding_pass_rate:.3f} "
        f"({report.grounding_passes}/{report.total_cases})"
    )


if __name__ == "__main__":
    main()
