"""Page-local evidence units and pair-symmetric retrieval, with no persisted index."""

import math
import re
from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader


@dataclass(frozen=True)
class Passage:
    id: str
    source: str
    page: int
    text: str


def read_file(name: str, data: bytes) -> list[str]:
    if len(data) > 8_000_000:
        raise ValueError("Each file must be under 8 MB.")
    if name.lower().endswith(".pdf"):
        try:
            pdf = PdfReader(BytesIO(data))
            if pdf.is_encrypted or len(pdf.pages) > 80:
                raise ValueError
            pages = [page.extract_text() or "" for page in pdf.pages]
        except Exception as exc:
            raise ValueError(
                "Use a readable, unlocked PDF of at most 80 pages."
            ) from exc
    elif Path(name).suffix.lower() in (".txt", ".md"):
        pages = data.decode("utf-8-sig").split("\f")
    else:
        raise ValueError("Choose PDF, UTF-8 TXT or Markdown.")
    if not any(p.strip() for p in pages):
        raise ValueError("No extractable text. Run OCR first for scanned papers.")
    return pages


def index(documents: list[tuple[str, list[str]]]) -> list[Passage]:
    if sum(len(s) for _, pages in documents for s in pages) > 600_000:
        raise ValueError("Use at most 600,000 characters of extracted text.")
    rows = []
    for doc, (name, pages) in enumerate(documents, 1):
        for page, raw in enumerate(pages, 1):
            text = " ".join(raw.split())
            for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"])", text):
                while sentence:
                    end = len(sentence)
                    if end > 650:
                        end = sentence.rfind(" ", 300, 650)
                        if end < 0:
                            end = 650
                    rows.append(
                        Passage(
                            f"E{len(rows) + 1}", f"{doc} · {name}", page, sentence[:end]
                        )
                    )
                    sentence = sentence[end:].strip()
                    if len(rows) > 8000:
                        raise ValueError(
                            "Too many sentences. Select a shorter document."
                        )
    if not rows:
        raise ValueError("Add a paper or paste its text.")
    return rows


STOP = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "had",
    "has",
    "have",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "was",
    "were",
    "with",
}


def words(text):
    return [w for w in re.findall(r"\w+(?:\.\d+)?%?", text.casefold()) if w not in STOP]


def grams(text):
    return Counter(t[i : i + 3] for t in words(text) for i in range(len(t) - 2))


def norm(counts):
    return math.sqrt(sum(v * v for v in counts.values())) or 1


class Search:
    def __init__(self, rows):
        self.rows = rows
        self.tf = [Counter(words(p.text)) for p in rows]
        self.length = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.length) / len(rows) or 1
        self.df = Counter(t for c in self.tf for t in c)
        self.char = [grams(p.text) for p in rows]
        self.norms = [norm(c) for c in self.char]

    def ranking(self, query, method):
        if method == "bm25":
            idf = {
                t: math.log(
                    1 + (len(self.rows) - self.df[t] + 0.5) / (self.df[t] + 0.5)
                )
                for t in sorted(set(words(query)))
            }
            scores = [
                sum(
                    idf[t]
                    * tf[t]
                    * 2.5
                    / (tf[t] + 1.5 * (0.25 + 0.75 * length / self.avg))
                    for t in idf
                    if t in tf
                )
                for tf, length in zip(self.tf, self.length)
            ]
        elif method == "char":
            q = grams(query)
            n = norm(q)
            scores = [
                sum(c[t] * v for t, v in q.items()) / (d * n)
                for c, d in zip(self.char, self.norms)
            ]
        else:
            raise ValueError("Unknown retriever.")
        return sorted(
            (i for i, s in enumerate(scores) if s > 0), key=lambda i: -scores[i]
        )

    def shared(self, claims, method="fusion", k=5):
        # Canonical iteration order ensures side swaps cannot break ties differently.
        scores = Counter()
        methods = ["bm25", "char"] if method == "fusion" else [method]
        for query in sorted(set(claims)):
            for m in methods:
                for rank, i in enumerate(self.ranking(query, m)[:30], 1):
                    scores[i] += 1 / (60 + rank)
        return [self.rows[i] for i in sorted(scores, key=lambda i: (-scores[i], i))[:k]]
