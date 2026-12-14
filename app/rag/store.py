"""Hybrid index: hashed or neural dense vectors plus BM25.

FAISS IndexFlatIP is used when faiss is installed. Otherwise search is a
NumPy inner product over normalized vectors, which is the same ranking.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

import numpy as np

from app.rag.embeddings import build_embedder, tokenize


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.docs = docs
        self.k1 = k1
        self.b = b
        self.n = len(docs)
        self.df: dict[str, int] = {}
        self.lengths = [len(doc) for doc in docs]
        self.avgdl = (sum(self.lengths) / self.n) if self.n else 0.0
        for doc in docs:
            for term in set(doc):
                self.df[term] = self.df.get(term, 0) + 1

    def score(self, query: list[str], index: int) -> float:
        if not self.n or not query:
            return 0.0
        doc = self.docs[index]
        if not doc:
            return 0.0
        counts: dict[str, int] = {}
        for term in doc:
            counts[term] = counts.get(term, 0) + 1
        total = 0.0
        for term in query:
            freq = counts.get(term, 0)
            if not freq:
                continue
            df = self.df.get(term, 0)
            idf = float(np.log(1 + (self.n - df + 0.5) / (df + 0.5)))
            denom = freq + self.k1 * (1 - self.b + self.b * self.lengths[index] / (self.avgdl or 1))
            total += idf * (freq * (self.k1 + 1)) / denom
        return total


class VectorStore:
    def __init__(self, data_dir: Path, embedder):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.embedder = embedder
        self.items: list[dict] = []
        self.vectors: np.ndarray | None = None
        self._bm25: BM25 | None = None
        self._lock = threading.Lock()
        self.backend = "numpy"

    @property
    def path_meta(self) -> Path:
        return self.data_dir / "index.json"

    @property
    def path_vectors(self) -> Path:
        return self.data_dir / "vectors.npy"

    def load(self) -> None:
        if not self.path_meta.exists() or not self.path_vectors.exists():
            return
        payload = json.loads(self.path_meta.read_text(encoding="utf-8"))
        if payload.get("embedder") != self.embedder.name:
            texts = [item["text"] for item in payload.get("items", [])]
            self.items = []
            self.vectors = None
            if texts:
                self.add_many(payload["items"], already_scored=False, raw_items=True)
            return
        self.items = payload.get("items", [])
        self.vectors = np.load(self.path_vectors)
        self._rebuild_bm25()

    def add(self, item: dict) -> str:
        self.add_many([item])
        return item["id"]

    def add_many(self, items: list[dict], already_scored: bool = False, raw_items: bool = False) -> None:
        if not items:
            return
        with self._lock:
            if raw_items:
                prepared = items
            else:
                prepared = items
            texts = [item["text"] for item in prepared]
            fresh = _normalize(self.embedder.embed(texts))
            if self.vectors is None or len(self.items) == 0:
                self.vectors = fresh
                self.items = list(prepared)
            else:
                if fresh.shape[1] != self.vectors.shape[1]:
                    raise ValueError("Embedding width changed. Clear the data directory and reindex.")
                self.vectors = np.vstack([self.vectors, fresh])
                self.items.extend(prepared)
            self._rebuild_bm25()
            self._save_locked()

    def _rebuild_bm25(self) -> None:
        docs = [tokenize(f"{item.get('title', '')} {item.get('text', '')}") for item in self.items]
        self._bm25 = BM25(docs)

    def _save_locked(self) -> None:
        payload = {"embedder": self.embedder.name, "items": self.items}
        self.path_meta.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        if self.vectors is not None:
            np.save(self.path_vectors, self.vectors)

    def search(self, query: str, k: int = 4) -> list[dict]:
        with self._lock:
            if not self.items or self.vectors is None or self._bm25 is None:
                return []
            qvec = self.embedder.embed([query])[0]
            dense_scores, backend = _dense_scores(self.vectors, qvec)
            self.backend = backend
            qtokens = tokenize(query)
            bm = np.asarray([self._bm25.score(qtokens, i) for i in range(len(self.items))], dtype=np.float32)
            bm_norm = bm / bm.max() if bm.max() > 0 else bm
            neural = self.embedder.name != "hash-v1"
            dense_weight = 0.75 if neural else 0.35
            hybrid = dense_weight * dense_scores + (1 - dense_weight) * bm_norm
            order = np.argsort(-hybrid)
            hits: list[dict] = []
            for index in order:
                idx = int(index)
                dense = float(dense_scores[idx])
                lexical = float(bm[idx])
                if lexical <= 0 and dense < (0.45 if neural else 0.28):
                    continue
                if hybrid[idx] <= 0:
                    continue
                item = dict(self.items[idx])
                item["score"] = round(float(hybrid[idx]), 4)
                hits.append(item)
                if len(hits) >= k:
                    break
            return hits


def _normalize(matrix: np.ndarray) -> np.ndarray:
    matrix = np.asarray(matrix, dtype=np.float32)
    if matrix.ndim == 1:
        matrix = matrix.reshape(1, -1)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


def _dense_scores(matrix: np.ndarray, query: np.ndarray) -> tuple[np.ndarray, str]:
    query = _normalize(query)[0]
    try:
        import faiss

        index = faiss.IndexFlatIP(matrix.shape[1])
        index.add(np.ascontiguousarray(matrix.astype(np.float32)))
        scores, indices = index.search(np.ascontiguousarray(query.reshape(1, -1).astype(np.float32)), matrix.shape[0])
        aligned = np.zeros(matrix.shape[0], dtype=np.float32)
        for score, idx in zip(scores[0], indices[0]):
            if int(idx) >= 0:
                aligned[int(idx)] = float(score)
        return aligned, "faiss"
    except Exception:
        return matrix @ query.astype(np.float32), "numpy"


def make_store(data_dir: Path, kind: str, api_key: str | None, base_url: str) -> VectorStore:
    embedder = build_embedder(kind, api_key=api_key, base_url=base_url)
    store = VectorStore(data_dir, embedder)
    store.load()
    return store
