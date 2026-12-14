"""Turn tool observations into a cited dossier."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from app.agent.llm import LLM
from app.agent.prompts import DOSSIER_INSTRUCTION
from app.guardrails import neutralize
from app.schemas import Citation, Dossier, Finding, Plan, ToolResult


def _title(goal: str) -> str:
    clean = " ".join(goal.strip().rstrip(".").split())
    if len(clean) <= 88:
        return clean
    cut = clean[:85].rsplit(" ", 1)[0]
    return cut + "…"


def _tidy(text: str, limit: int = 420) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%d %B %Y %H:%M UTC")


def synthesize(goal: str, plan: Plan, results: list[ToolResult], llm: LLM | None, window: str) -> Dossier:
    local = _local_dossier(goal, results)
    if llm and llm.enabled:
        revised = _llm_dossier(goal, local, llm, window)
        if revised and revised.findings:
            return revised
    return local


def _local_dossier(goal: str, results: list[ToolResult]) -> Dossier:
    citations: list[Citation] = []
    pool: list[tuple[str, Finding]] = []
    seen: set[str] = set()
    for result in results:
        if not result.ok:
            continue
        for snippet in result.snippets:
            text = _tidy(snippet.text)
            key = text.lower()[:180]
            if len(text) < 40 or key in seen:
                continue
            if text.startswith("#") or text.startswith("Finding ·"):
                continue
            seen.add(key)
            cid = len(citations) + 1
            locator = snippet.url or snippet.chunk_id or result.query or "desk"
            citations.append(
                Citation(
                    id=cid,
                    title=snippet.title or result.tool,
                    locator=locator,
                    kind=snippet.kind or result.tool,
                    excerpt=_tidy(snippet.text, 280),
                )
            )
            pool.append((snippet.kind or "library", Finding(statement=text, citation_ids=[cid])))
    findings = _diversify(pool)
    gaps = _gaps(results, findings)
    used = {cid for finding in findings for cid in finding.citation_ids}
    citations = [citation for citation in citations if citation.id in used]
    web = sum(1 for result in results if result.tool == "web_search" and result.ok and result.snippets)
    library = sum(1 for result in results if result.tool == "vector_search" and result.snippets)
    ledger = sum(1 for result in results if result.tool == "sql_query" and result.snippets)
    if findings:
        summary = (
            f"This brief answers: {goal.strip()} "
            f"It uses {len(findings)} sourced notes from {web} web result set{'s' if web != 1 else ''}, "
            f"{library} library search{'es' if library != 1 else ''}, and {ledger} ledger quer{'ies' if ledger != 1 else 'y'}. "
            "Figures that did not appear in a source are left out."
        )
    else:
        summary = f"No source supported a finding for: {goal.strip()}"
    return Dossier(
        title=_title(goal),
        goal=goal,
        summary=summary,
        findings=findings,
        gaps=gaps,
        citations=citations,
        generated_at=_stamp(),
        engine="local",
    )


def _diversify(pool: list[tuple[str, Finding]], limit: int = 8) -> list[Finding]:
    buckets: dict[str, list[Finding]] = {"web": [], "library": [], "ledger": [], "memory": []}
    for kind, finding in pool:
        buckets.setdefault(kind, []).append(finding)
    ordered: list[Finding] = []
    while len(ordered) < limit and any(buckets.values()):
        for kind in ("web", "library", "ledger", "memory"):
            if buckets.get(kind):
                ordered.append(buckets[kind].pop(0))
            if len(ordered) >= limit:
                break
    return ordered


def _gaps(results: list[ToolResult], findings: list[Finding]) -> list[str]:
    gaps: list[str] = []
    web_runs = [result for result in results if result.tool == "web_search"]
    if web_runs and not any(result.ok and result.snippets for result in web_runs):
        gaps.append("Live web search did not return a usable page, so public prices and certificates stay unconfirmed.")
    for result in results:
        if not result.ok and result.error:
            gaps.append(f"{result.tool} did not complete for “{result.query}”: {result.error}")
    if not findings:
        gaps.append("The desk did not invent a finding to fill the gap.")
    else:
        gaps.append("Vendor certificates and live prices still need the primary page opened on the day you rely on them.")
    # de-duplicate while keeping order
    unique: list[str] = []
    for gap in gaps:
        if gap not in unique:
            unique.append(gap)
    return unique[:6]


def _llm_dossier(goal: str, local: Dossier, llm: LLM, window: str) -> Dossier | None:
    blocks = []
    for citation in local.citations:
        blocks.append(f"[{citation.id}] ({citation.kind}) {citation.title} — {citation.locator}\n{citation.excerpt}")
    if not blocks:
        return None
    payload = llm.complete(
        f"{DOSSIER_INSTRUCTION}\n\nGoal:\n{goal}\n\nWorking memory:\n{window or '(empty)'}\n\nSources:\n"
        + "\n\n".join(blocks)
    )
    if not payload:
        return None
    valid = {citation.id for citation in local.citations}
    findings: list[Finding] = []
    for raw in payload.get("findings") or []:
        statement = neutralize(str(raw.get("statement") or ""), 500)
        ids = [int(item) for item in raw.get("citation_ids") or [] if _is_int(item) and int(item) in valid]
        if not statement or not ids or "[untrusted instruction removed]" in statement and len(statement) < 80:
            continue
        findings.append(Finding(statement=statement, citation_ids=ids))
    if not findings:
        return None
    used = {cid for finding in findings for cid in finding.citation_ids}
    gaps = [str(item)[:300] for item in (payload.get("gaps") or [])][:6]
    summary = neutralize(str(payload.get("summary") or local.summary), 800)
    title = neutralize(str(payload.get("title") or local.title), 120)
    return Dossier(
        title=title or local.title,
        goal=goal,
        summary=summary or local.summary,
        findings=findings[:8],
        gaps=gaps or local.gaps,
        citations=[citation for citation in local.citations if citation.id in used],
        generated_at=_stamp(),
        engine="llm",
    )


def _is_int(value) -> bool:
    try:
        int(value)
        return True
    except (TypeError, ValueError):
        return False
