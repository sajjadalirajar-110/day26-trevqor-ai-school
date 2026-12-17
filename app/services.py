from __future__ import annotations

import csv
import hashlib
import math
import re
from dataclasses import dataclass
from pathlib import Path

from app.config import Settings
from app.providers.base import GROUNDING_FALLBACK_ANSWER, LLMProvider
from app.providers.factory import create_provider

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
@dataclass(frozen=True)
class RAGResult:
    answer: str
    sources: list[dict]
    score: float


class RAGProvider:
    def __init__(
        self,
        settings: Settings,
        documents_dir: Path | None = None,
        provider: LLMProvider | None = None,
    ) -> None:
        self.settings = settings
        self.provider = provider or create_provider(settings)
        self.documents_dir = documents_dir or (
            Path(__file__).resolve().parent.parent / "documents"
        )
        self.chunks = self._load_chunks()

    def _load_chunks(self) -> list[dict]:
        chunks: list[dict] = []
        for path in sorted(self.documents_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            for section in re.split(r"\n(?=#{1,6}\s)", text):
                section = section.strip()
                if section:
                    chunks.append(
                        {
                            "source": path.name,
                            "text": section,
                            "vector": self._embed(section),
                        }
                    )
        if not chunks:
            raise RuntimeError("No markdown policy documents found")
        return chunks

    @staticmethod
    def _embed(text: str) -> list[float]:
        vector = [0.0] * 256
        for token in TOKEN_PATTERN.findall(text.lower()):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=4).digest()
            index = int.from_bytes(digest, "big") % len(vector)
            vector[index] += 1.0
        norm = math.sqrt(sum(value * value for value in vector))
        if norm:
            vector = [value / norm for value in vector]
        return vector

    @staticmethod
    def _cosine(left: list[float], right: list[float]) -> float:
        return sum(a * b for a, b in zip(left, right, strict=True))

    def retrieve(self, question: str, top_k: int | None = None) -> list[dict]:
        query_vector = self._embed(question)
        ranked = [
            {
                "source": chunk["source"],
                "text": chunk["text"],
                "score": self._cosine(query_vector, chunk["vector"]),
            }
            for chunk in self.chunks
        ]
        ranked.sort(key=lambda item: (-item["score"], item["source"], item["text"]))
        return ranked[: top_k or self.settings.rag_top_k]

    def ask(self, question: str) -> RAGResult:
        ranked = self.retrieve(question)
        if not ranked or ranked[0]["score"] < self.settings.rag_min_score:
            return RAGResult(
                answer=GROUNDING_FALLBACK_ANSWER,
                sources=[],
                score=0.0,
            )
        answer, _usage = self.provider.answer(question, ranked)
        sources = [
            {
                "source": item["source"],
                "score": round(item["score"], 4),
                "excerpt": item["text"][:240],
            }
            for item in ranked
        ]
        return RAGResult(
            answer=answer,
            sources=sources,
            score=round(ranked[0]["score"], 4),
        )


class AttendanceService:
    def __init__(
        self,
        csv_path: Path | None = None,
        threshold_percent: float = 90.0,
    ) -> None:
        self.csv_path = csv_path or (
            Path(__file__).resolve().parent.parent / "data" / "attendance.csv"
        )
        self.threshold_percent = threshold_percent

    def summarize(self) -> dict:
        if not self.csv_path.exists():
            raise RuntimeError(f"Attendance CSV not found: {self.csv_path}")
        rows: list[dict] = []
        with self.csv_path.open(encoding="utf-8", newline="") as csv_file:
            for row in csv.DictReader(csv_file):
                rows.append(
                    {
                        "name": row["name"].strip(),
                        "attendance_percent": float(row["attendance_percent"]),
                    }
                )
        if not rows:
            raise RuntimeError("Attendance CSV contains no rows")
        average = sum(row["attendance_percent"] for row in rows) / len(rows)
        below = [
            row
            for row in rows
            if row["attendance_percent"] < self.threshold_percent
        ]
        below.sort(key=lambda row: (row["name"], row["attendance_percent"]))
        names = ", ".join(
            f"{row['name']} ({row['attendance_percent']:.0f}%)" for row in below
        )
        summary = (
            f"Total students: {len(rows)}. "
            f"Average attendance: {average:.1f}%. "
            f"{len(below)} students below {self.threshold_percent:.0f}%"
        )
        if names:
            summary += f": {names}."
        else:
            summary += "."
        return {
            "total_students": len(rows),
            "average_attendance_percent": round(average, 1),
            "threshold_percent": self.threshold_percent,
            "below_threshold_count": len(below),
            "below_threshold_students": below,
            "summary": summary,
        }


class ReportGenerator:
    @staticmethod
    def generate(attendance: dict, qa_records: list) -> dict:
        qa_context = [
            {"question": record.question, "answer": record.answer}
            for record in qa_records
        ]
        if qa_context:
            qa_lines = "\n".join(
                f"- {item['question']}: {item['answer']}" for item in qa_context
            )
        else:
            qa_lines = "- No QA context available."
        report_text = (
            "Trevqor AI School Intelligence Report\n"
            f"{attendance['summary']}\n"
            "QA context:\n"
            f"{qa_lines}"
        )
        return {
            "report_text": report_text,
            "attendance_summary": attendance,
            "qa_context": qa_context,
        }
