"""Pydantic models for requests, tool observations, and dossiers."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class APIModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class PlanStep(APIModel):
    id: str
    title: str
    tool: str
    detail: str = ""
    sql: str | None = None
    status: str = "pending"


class Plan(APIModel):
    goal: str
    rationale: str
    steps: list[PlanStep]


class Snippet(APIModel):
    title: str
    text: str
    url: str | None = None
    chunk_id: str | None = None
    kind: str = "web"


class ToolResult(APIModel):
    tool: str
    ok: bool
    query: str
    summary: str = ""
    snippets: list[Snippet] = Field(default_factory=list)
    error: str | None = None


class Citation(APIModel):
    id: int
    title: str
    locator: str
    kind: str
    excerpt: str


class Finding(APIModel):
    statement: str
    citation_ids: list[int]


class Dossier(APIModel):
    title: str
    goal: str
    summary: str
    findings: list[Finding]
    gaps: list[str]
    citations: list[Citation]
    generated_at: str
    engine: str


class StreamEvent(APIModel):
    type: str
    text: str | None = None
    plan: Plan | None = None
    tool: str | None = None
    step_id: str | None = None
    result: ToolResult | None = None
    dossier: Dossier | None = None
    session_id: str | None = None


class InvestigationRequest(APIModel):
    goal: str = Field(min_length=12, max_length=2000)
    session_id: str | None = None
    api_key: str | None = None
    base_url: str | None = None
    model: str | None = None


class SqlRequest(APIModel):
    sql: str = Field(min_length=6, max_length=2000)


class SearchRequest(APIModel):
    query: str = Field(min_length=2, max_length=500)


class LLMOverride(APIModel):
    api_key: str | None = None
    base_url: str | None = None
    model: str | None = None
