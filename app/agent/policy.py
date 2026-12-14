"""Plan-and-solve policy used when a model is absent, and as the fallback when one fails."""

from __future__ import annotations

import re

from app.schemas import Plan, PlanStep
from app.seed import VENDOR_NAMES

VENDOR_SQL = (
    "SELECT name, hq_country, segment, api_focus, pricing_model, certifications, website "
    "FROM vendors WHERE market = 'Europe' ORDER BY watch_rank LIMIT 6"
)
REGULATION_SQL = (
    "SELECT code, jurisdiction, summary, source_url FROM regulations ORDER BY code LIMIT 12"
)


def facets_for(goal: str) -> list[str]:
    text = goal.lower()
    facets: list[str] = []
    if re.search(r"pric|cost|fee|rate", text):
        facets.append("pricing")
    if re.search(r"secur|complian|certif|iso\b|soc\b|dora|gdpr|psd2", text):
        facets.append("security compliance")
    if re.search(r"coverage|countr|market", text):
        facets.append("market coverage")
    return facets


def mentioned_vendors(goal: str) -> list[str]:
    found = []
    for name in VENDOR_NAMES:
        if re.search(rf"\b{re.escape(name)}\b", goal, re.IGNORECASE):
            found.append(name)
    return found


def _wants_vendors(goal: str) -> bool:
    return bool(re.search(r"vendor|fintech|api|ledger|competitor|pric|bank|payment", goal, re.IGNORECASE))


def _wants_regulations(goal: str) -> bool:
    return bool(re.search(r"complian|secur|regulat|dora|gdpr|psd2|sca|resilien", goal, re.IGNORECASE))


def web_queries(goal: str) -> list[str]:
    names = mentioned_vendors(goal)
    facet = " ".join(facets_for(goal)[:2]).strip()
    if names:
        label = facet or "official documentation"
        return [f"{name} {label}".strip() for name in names[:3]]
    queries: list[str] = []
    lowered = goal.lower()
    if "pric" in lowered:
        queries.append("European open banking API pricing TrueLayer Tink Yapily")
    if re.search(r"complian|secur|dora|iso|soc", lowered):
        queries.append("European open banking API ISO 27001 SOC 2 security compliance")
    if not queries:
        queries.append(re.sub(r"\s+", " ", goal).strip())
    return queries[:3]


def build_plan(goal: str) -> Plan:
    steps: list[PlanStep] = []
    counter = 0

    def add(title: str, tool: str, detail: str = "", sql: str | None = None) -> None:
        nonlocal counter
        counter += 1
        steps.append(PlanStep(id=f"s{counter}", title=title, tool=tool, detail=detail, sql=sql))

    add("Search the internal library", "vector_search", detail=goal.strip())
    if _wants_vendors(goal):
        add("Read the vendor ledger", "sql_query", detail="European vendor watchlist", sql=VENDOR_SQL)
    if _wants_regulations(goal):
        add("Read the regulation ledger", "sql_query", detail="EU regulatory notes", sql=REGULATION_SQL)
    if not _wants_vendors(goal) and not _wants_regulations(goal):
        add("Read the vendor ledger", "sql_query", detail="European vendor watchlist", sql=VENDOR_SQL)
    for query in web_queries(goal):
        add(f"Search the open web for {query}", "web_search", detail=query)
    add("Compile a cited dossier", "finish", detail="Write only what the sources support.")
    return Plan(
        goal=goal,
        rationale=(
            "Check the library and the ledger first, then verify names and claims on the open web. "
            "Stop when the source budget is spent, and write only what those sources support."
        ),
        steps=steps,
    )


def names_from_snippets(snippets) -> list[str]:
    known = {name.lower(): name for name in VENDOR_NAMES}
    names: list[str] = []
    for snippet in snippets:
        title = (getattr(snippet, "title", "") or "").strip().lower()
        canonical = known.get(title)
        if canonical and canonical not in names:
            names.append(canonical)
    return names


def queries_for_new_entities(goal: str, names: list[str]) -> list[str]:
    facet = " ".join(facets_for(goal)[:2]).strip() or "official"
    queries = []
    for name in names[:3]:
        if re.search(rf"\b{re.escape(name)}\b", goal, re.IGNORECASE):
            continue
        queries.append(f"{name} {facet}".strip())
    return queries
