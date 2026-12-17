import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_env: str = "development"
    database_url: str = "sqlite:///./data/app.db"
    auth_secret_key: str = "dev-only-change-me"
    max_question_chars: int = 500
    rag_top_k: int = 3
    rag_min_score: float = 0.12

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            app_env=os.getenv("APP_ENV", "development"),
            database_url=os.getenv("DATABASE_URL", "sqlite:///./data/app.db"),
            auth_secret_key=os.getenv("AUTH_SECRET_KEY", "dev-only-change-me"),
            max_question_chars=int(os.getenv("MAX_QUESTION_CHARS", "500")),
            rag_top_k=int(os.getenv("RAG_TOP_K", "3")),
            rag_min_score=float(os.getenv("RAG_MIN_SCORE", "0.12")),
        )


def get_settings() -> Settings:
    return Settings.from_env()
