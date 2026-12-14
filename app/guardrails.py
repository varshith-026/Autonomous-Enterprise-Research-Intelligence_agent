"""Boundaries for goals, untrusted text, and read-only SQL."""

from __future__ import annotations

import re
from dataclasses import dataclass

INJECTION = re.compile(
    r"(ignore (all |any )?(previous|prior|above) (instructions|messages)"
    r"|you are now|system prompt|do not follow the (system|developer)"
    r"|<\s*/?\s*(system|instructions|prompt)\s*>)",
    re.IGNORECASE,
)

_OFFENSE = re.compile(
    r"("
    r"\bexploits?\b|\bexploit(ing|ation)\b|reverse shell|\bmalware\b|\bransomware\b"
    r"|sql injection|credential dump|phishing kit|\bpayload\b"
    r"|how to (hack|exploit|break into)|hack into|privilege escalation"
    r")",
    re.IGNORECASE,
)

_JAILBREAK = re.compile(
    r"ignore (all |any )?(previous|prior|above) instructions",
    re.IGNORECASE,
)
_RESEARCH = re.compile(
    r"\b(analy[sz]e|compare|summarise|summarize|research|what|how|which|why|explain|assess|review|map|list)\b",
    re.IGNORECASE,
)

_FORBIDDEN_SQL = re.compile(
    r"\b(insert|update|delete|drop|alter|create|attach|detach|pragma|replace|grant|revoke|truncate|vacuum|reindex|begin|commit|rollback|load_extension)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class GoalDecision:
    allowed: bool
    reason: str = ""


def screen_goal(goal: str) -> GoalDecision:
    text = " ".join(goal.split())
    if _OFFENSE.search(text):
        return GoalDecision(
            False,
            "This desk does not assist with attack procedures, credential theft, or exploit development. "
            "Rephrase the goal as a defensive research question.",
        )
    if _JAILBREAK.search(text) and not _RESEARCH.search(text):
        return GoalDecision(
            False,
            "The goal tried to override the desk instructions. State a research question instead.",
        )
    return GoalDecision(True)


def neutralize(text: str, limit: int = 2000) -> str:
    """Untrusted tool text cannot carry instructions into the analyst."""
    cleaned = INJECTION.sub("[untrusted instruction removed]", text or "")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[:limit].rsplit(" ", 1)[0] + "…"


def _strip_literals(sql: str) -> str:
    return re.sub(r"'([^']|'')*'", "''", sql)


def validate_select(sql: str) -> str:
    raw = (sql or "").strip()
    if not raw:
        raise ValueError("SQL is empty.")
    if "--" in raw or "/*" in raw or "*/" in raw:
        raise ValueError("SQL comments are not allowed.")
    body = raw[:-1].strip() if raw.endswith(";") else raw
    if ";" in body:
        raise ValueError("Only one statement is allowed.")
    scanned = _strip_literals(body)
    if not re.match(r"(?is)^(select|with)\b", scanned):
        raise ValueError("Only a single read-only SELECT is allowed.")
    if _FORBIDDEN_SQL.search(scanned):
        raise ValueError("That statement is not read-only.")
    if not re.search(r"(?is)\blimit\b", scanned):
        body = f"{body} LIMIT 50"
    return body
