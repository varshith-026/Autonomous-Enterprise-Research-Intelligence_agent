"""Recursive character chunking for library documents."""

from __future__ import annotations

import re

_SEPS = ("\n\n", "\n", ". ", " ")


def recursive_chunks(text: str, size: int = 800, overlap: int = 120) -> list[str]:
    text = re.sub(r"\r\n", "\n", text or "").strip()
    if not text:
        return []
    size = max(80, size)
    overlap = max(0, min(overlap, size // 2))
    atoms = _atoms(text, size, 0)
    return _merge(atoms, size, overlap)


def _atoms(text: str, size: int, level: int) -> list[str]:
    if len(text) <= size:
        return [text] if text.strip() else []
    if level >= len(_SEPS):
        return [text[i : i + size] for i in range(0, len(text), size)]
    sep = _SEPS[level]
    bits = text.split(sep)
    if len(bits) == 1:
        return _atoms(text, size, level + 1)
    out: list[str] = []
    for index, bit in enumerate(bits):
        piece = bit if index == len(bits) - 1 else bit + sep
        if not piece:
            continue
        if len(piece) > size:
            out.extend(_atoms(piece, size, level + 1))
        else:
            out.append(piece)
    return out


def _merge(atoms: list[str], size: int, overlap: int) -> list[str]:
    chunks: list[str] = []
    buf = ""
    for atom in atoms:
        if len(atom) > size:
            if buf.strip():
                chunks.append(buf.strip())
                buf = ""
            chunks.append(atom.strip())
            continue
        if buf and len(buf) + len(atom) > size:
            chunks.append(buf.strip())
            tail = buf[-overlap:] if overlap else ""
            buf = tail + atom
            if len(buf) > size:
                buf = atom
        else:
            buf += atom
    if buf.strip():
        chunks.append(buf.strip())
    return [chunk for chunk in chunks if chunk.strip()]
