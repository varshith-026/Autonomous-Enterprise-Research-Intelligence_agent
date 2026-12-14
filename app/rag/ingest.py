"""Document readers for Markdown, HTML, and PDF."""

from __future__ import annotations

import html
import re
from pathlib import Path

from app.rag.chunking import recursive_chunks


def read_document(path: Path, raw: bytes | None = None) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _pdf_text(path, raw)
    if raw is None:
        text = path.read_text(encoding="utf-8", errors="replace")
    else:
        text = raw.decode("utf-8", errors="replace")
    if suffix in {".html", ".htm"}:
        return html_to_text(text)
    return text.strip()


def html_to_text(raw: str) -> str:
    without = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw)
    without = re.sub(r"(?s)<[^>]+>", " ", without)
    without = html.unescape(without)
    without = re.sub(r"[ \t]{2,}", " ", without)
    without = re.sub(r"\n{3,}", "\n\n", without)
    return without.strip()


def _pdf_text(path: Path, raw: bytes | None) -> str:
    from pypdf import PdfReader
    import io

    reader = PdfReader(io.BytesIO(raw) if raw is not None else str(path))
    pages = [(page.extract_text() or "") for page in reader.pages]
    return "\n\n".join(part.strip() for part in pages if part.strip())


def slugify(name: str) -> str:
    stem = Path(name).stem.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")
    return slug or "document"


def tidy_prose(text: str) -> str:
    text = re.sub(r"^#{1,6}\s*", "", text or "", flags=re.MULTILINE)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"`+", "", text)
    return re.sub(r"\s+", " ", text).strip()


def chunks_for(doc_id: str, title: str, text: str, source: str, url: str | None, kind: str = "library") -> list[dict]:
    items = []
    for index, chunk in enumerate(recursive_chunks(text)):
        prose = tidy_prose(chunk)
        if len(prose) < 40:
            continue
        items.append(
            {
                "id": f"{doc_id}-{index:03d}",
                "title": title,
                "text": prose,
                "source": source,
                "url": url,
                "kind": kind,
            }
        )
    return items
