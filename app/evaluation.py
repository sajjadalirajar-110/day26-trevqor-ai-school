from app.config import Settings
from app.services import RAGProvider

EVALUATION_PAIRS = [
    ("How are absences recorded?", "attendance-policy.md"),
    ("How should teachers handle student work?", "academic-integrity.md"),
    ("How should student data be protected?", "data-security.md"),
    ("How is remote work handled?", "remote-work.md"),
]


def run_evaluation() -> float:
    settings = Settings()
    rag = RAGProvider(settings)
    hits = 0
    for question, expected_source in EVALUATION_PAIRS:
        results = rag.retrieve(question, top_k=settings.rag_top_k)
        if any(result["source"] == expected_source for result in results):
            hits += 1
    return hits / len(EVALUATION_PAIRS)


def main() -> None:
    hit_rate = run_evaluation()
    print(f"RAG hit rate@{Settings().rag_top_k}: {hit_rate:.3f}")


if __name__ == "__main__":
    main()
