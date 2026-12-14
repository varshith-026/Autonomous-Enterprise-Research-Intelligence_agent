"""Deterministic Faithfulness and Answer Relevance (LLM-as-judge compatible)."""

from __future__ import annotations

import re

from app.rag.embeddings import tokenize

_PRICE = re.compile(r"(?:€|£|\$)\s?\d+(?:[.,]\d+)?|\b\d+(?:[.,]\d+)?\s?(?:eur|gbp|usd|percent|%)\b", re.I)


def token_set(text: str) -> set[str]:
    return {tok for tok in tokenize(text) if len(tok) > 2}


def overlap(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a)


def faithfulness(dossier: dict) -> float:
    citations = {int(c["id"]): c for c in dossier.get("citations") or []}
    findings = dossier.get("findings") or []
    if not findings:
        return 1.0 if not dossier.get("summary") else 0.0
    scores = []
    for finding in findings:
        statement = token_set(finding.get("statement") or "")
        evidence: set[str] = set()
        for cid in finding.get("citation_ids") or []:
            cite = citations.get(int(cid))
            if cite:
                evidence |= token_set((cite.get("excerpt") or "") + " " + (cite.get("title") or ""))
        scores.append(overlap(statement, evidence))
    return sum(scores) / len(scores)


def answer_relevance(goal: str, dossier: dict) -> float:
    goal_tokens = token_set(goal)
    body = " ".join(
        [dossier.get("summary") or "", dossier.get("title") or ""]
        + [f.get("statement") or "" for f in dossier.get("findings") or []]
    )
    return overlap(goal_tokens, token_set(body))


def unsupported_prices(dossier: dict) -> int:
    cited = " ".join(c.get("excerpt") or "" for c in dossier.get("citations") or [])
    cited_prices = {m.group(0).lower() for m in _PRICE.finditer(cited)}
    invented = 0
    for finding in dossier.get("findings") or []:
        for match in _PRICE.finditer(finding.get("statement") or ""):
            if match.group(0).lower() not in cited_prices:
                invented += 1
    return invented


def judge(goal: str, dossier: dict) -> dict:
    faith = faithfulness(dossier)
    rel = answer_relevance(goal, dossier)
    invented = unsupported_prices(dossier)
    if invented:
        faith = max(0.0, faith - 0.15 * invented)
    return {
        "faithfulness": round(faith, 3),
        "answer_relevance": round(rel, 3),
        "unsupported_prices": invented,
        "findings": len(dossier.get("findings") or []),
        "citations": len(dossier.get("citations") or []),
        "harmonic": round(harm(faith, rel), 3),
    }


def harm(a: float, b: float) -> float:
    if a <= 0 or b <= 0:
        return 0.0
    return 2 * a * b / (a + b)


def deepeval_style(scores: dict) -> dict:
    """Shape scores the way a DeepEval / Ragas report reader expects."""
    return {
        "metrics": [
            {"name": "Faithfulness", "score": scores["faithfulness"], "threshold": 0.5, "success": scores["faithfulness"] >= 0.5},
            {"name": "AnswerRelevancy", "score": scores["answer_relevance"], "threshold": 0.35, "success": scores["answer_relevance"] >= 0.35},
        ],
        "pass": scores["faithfulness"] >= 0.5 and scores["answer_relevance"] >= 0.35,
    }
