"""Dense embeddings.

The default embedder is a local hashed bag of tokens so the service boots
without a model download. OpenAI and sentence-transformers are optional.
"""

from __future__ import annotations

import hashlib
import math
import re

import numpy as np

_TOKEN = re.compile(r"[a-z0-9][a-z0-9'+.-]{1,}", re.IGNORECASE)
DIM = 384


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in _TOKEN.finditer(text or "")]


def _bucket(token: str) -> int:
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "little") % DIM


class HashEmbedder:
    name = "hash-v1"

    def embed(self, texts: list[str]) -> np.ndarray:
        matrix = np.zeros((len(texts), DIM), dtype=np.float32)
        for row, text in enumerate(texts):
            tokens = tokenize(text)
            if not tokens:
                continue
            for token in tokens:
                matrix[row, _bucket(token)] += 1.0
            for left, right in zip(tokens, tokens[1:]):
                matrix[row, _bucket(left + "_" + right)] += 0.5
            norm = float(np.linalg.norm(matrix[row]))
            if norm:
                matrix[row] /= norm
        return matrix


class OpenAIEmbedder:
    name = "openai"

    def __init__(self, api_key: str, base_url: str, model: str = "text-embedding-3-small"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    def embed(self, texts: list[str]) -> np.ndarray:
        import httpx

        response = httpx.post(
            f"{self.base_url}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "input": texts},
            timeout=60,
        )
        response.raise_for_status()
        rows = sorted(response.json()["data"], key=lambda item: item["index"])
        return np.asarray([row["embedding"] for row in rows], dtype=np.float32)


class SentenceTransformerEmbedder:
    name = "sbert-minilm"

    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer("all-MiniLM-L6-v2")

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors = self.model.encode(texts, normalize_embeddings=True)
        return np.asarray(vectors, dtype=np.float32)


def build_embedder(kind: str, api_key: str | None = None, base_url: str = ""):
    if kind == "openai" and api_key:
        return OpenAIEmbedder(api_key, base_url or "https://api.openai.com/v1")
    if kind == "sbert":
        try:
            return SentenceTransformerEmbedder()
        except Exception:
            return HashEmbedder()
    return HashEmbedder()


def cosine(left: np.ndarray, right: np.ndarray) -> float:
    denom = float(np.linalg.norm(left) * np.linalg.norm(right))
    if denom == 0 or math.isnan(denom):
        return 0.0
    return float(np.dot(left, right) / denom)
