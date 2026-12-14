"""The three desk tools: web, library, and ledger."""

from __future__ import annotations

from pathlib import Path

from app.db import run_sql
from app.guardrails import neutralize
from app.schemas import PlanStep, Snippet, ToolResult


class ToolRegistry:
    def __init__(self, store, db_path: Path):
        self.store = store
        self.db_path = Path(db_path)

    def run(self, step: PlanStep, settings=None) -> ToolResult:
        try:
            if step.tool == "web_search":
                from app.tools import web_search

                result = web_search.search_web(step.detail, settings=settings)
            elif step.tool == "vector_search":
                result = self._vector(step.detail)
            elif step.tool == "sql_query":
                result = run_sql(step.sql or step.detail, self.db_path)
            else:
                result = ToolResult(tool=step.tool, ok=False, query=step.detail, error=f"Unknown tool {step.tool}.")
        except Exception as exc:
            result = ToolResult(
                tool=step.tool,
                ok=False,
                query=step.detail or (step.sql or ""),
                error=f"{type(exc).__name__}: {exc}"[:300],
            )
        result.snippets = [
            snippet.model_copy(
                update={
                    "title": neutralize(snippet.title, 180),
                    "text": neutralize(snippet.text, 700),
                }
            )
            for snippet in result.snippets
        ]
        return result

    def _vector(self, query: str) -> ToolResult:
        hits = self.store.search(query, k=4)
        snippets = [
            Snippet(
                title=hit.get("title") or "Library note",
                text=hit.get("text") or "",
                url=hit.get("url"),
                chunk_id=hit.get("id"),
                kind=hit.get("kind") or "library",
            )
            for hit in hits
            if hit.get("text")
        ]
        summary = f"{len(snippets)} library passage{'s' if len(snippets) != 1 else ''}."
        if not snippets:
            summary = "Nothing in the library matched."
        return ToolResult(tool="vector_search", ok=True, query=query, summary=summary, snippets=snippets)
