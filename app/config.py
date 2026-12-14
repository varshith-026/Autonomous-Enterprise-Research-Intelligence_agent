"""Runtime configuration. Environment variables override defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _path(name: str, default: Path) -> Path:
    raw = os.environ.get(name)
    return Path(raw).expanduser() if raw else default


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    corpus_dir: Path
    openai_api_key: str | None
    openai_base_url: str
    model: str
    tavily_api_key: str | None
    embeddings: str
    max_steps: int

    @classmethod
    def load(cls) -> "Settings":
        key = os.environ.get("OPENAI_API_KEY") or None
        if key is not None and not key.strip():
            key = None
        tavily = os.environ.get("TAVILY_API_KEY") or None
        if tavily is not None and not tavily.strip():
            tavily = None
        try:
            steps = int(os.environ.get("MERIDIAN_MAX_STEPS", "8"))
        except ValueError:
            steps = 8
        return cls(
            data_dir=_path("MERIDIAN_DATA", ROOT / "data"),
            corpus_dir=_path("MERIDIAN_CORPUS", ROOT / "corpus"),
            openai_api_key=key,
            openai_base_url=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            model=os.environ.get("MERIDIAN_MODEL", "gpt-4o-mini"),
            tavily_api_key=tavily,
            embeddings=os.environ.get("MERIDIAN_EMBEDDINGS", "hash").strip().lower() or "hash",
            max_steps=max(3, min(steps, 16)),
        )
