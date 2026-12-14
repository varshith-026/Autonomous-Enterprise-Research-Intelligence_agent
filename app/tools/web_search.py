"""Live web search via Tavily when configured, otherwise DuckDuckGo HTML."""

from __future__ import annotations

from html.parser import HTMLParser
from urllib.parse import parse_qs, unquote, urlparse

import httpx

from app.guardrails import neutralize
from app.schemas import Snippet, ToolResult

_HEADERS = {
    "User-Agent": "MeridianResearch/1.0 (enterprise research desk)",
    "Accept": "text/html,application/json",
}


class _DDGParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._mode: str | None = None
        self._href: str | None = None
        self._buf: list[str] = []
        self.results: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: value or "" for key, value in attrs}
        classes = attr.get("class", "")
        if tag == "a" and "result__a" in classes:
            self._mode = "title"
            self._href = attr.get("href")
            self._buf = []
        elif tag in {"a", "td"} and "result__snippet" in classes:
            self._mode = "snippet"
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if self._mode == "title" and tag == "a":
            self.results.append(
                {
                    "title": " ".join("".join(self._buf).split()),
                    "url": _clean_href(self._href or ""),
                    "snippet": "",
                }
            )
            self._mode = None
        elif self._mode == "snippet" and tag in {"a", "td"}:
            text = " ".join("".join(self._buf).split())
            if self.results and text and not self.results[-1]["snippet"]:
                self.results[-1]["snippet"] = text
            self._mode = None

    def handle_data(self, data: str) -> None:
        if self._mode:
            self._buf.append(data)


def _clean_href(href: str) -> str:
    if href.startswith("//"):
        href = "https:" + href
    if "uddg=" in href:
        parsed = urlparse(href)
        values = parse_qs(parsed.query).get("uddg")
        if values:
            return unquote(values[0])
    return href


def _snippets_from_pairs(pairs: list[dict], limit: int) -> list[Snippet]:
    snippets: list[Snippet] = []
    for item in pairs:
        text = neutralize(item.get("snippet") or item.get("content") or "", limit=700)
        title = neutralize(item.get("title") or "Web result", limit=180)
        url = item.get("url") or ""
        if not text or not url.startswith("http"):
            continue
        snippets.append(Snippet(title=title, text=text, url=url, kind="web"))
        if len(snippets) >= limit:
            break
    return snippets


def _tavily(query: str, api_key: str, limit: int) -> list[Snippet]:
    response = httpx.post(
        "https://api.tavily.com/search",
        json={"api_key": api_key, "query": query, "max_results": limit, "search_depth": "basic"},
        timeout=20,
    )
    response.raise_for_status()
    return _snippets_from_pairs(response.json().get("results", []), limit)


def _duckduckgo(query: str, limit: int) -> list[Snippet]:
    response = httpx.post(
        "https://html.duckduckgo.com/html/",
        data={"q": query},
        headers=_HEADERS,
        timeout=15,
        follow_redirects=True,
    )
    response.raise_for_status()
    parser = _DDGParser()
    parser.feed(response.text)
    return _snippets_from_pairs(parser.results, limit)


def search_web(query: str, settings=None, limit: int = 4) -> ToolResult:
    query = " ".join((query or "").split())
    if not query:
        return ToolResult(tool="web_search", ok=False, query=query, error="Empty search query.")
    errors: list[str] = []
    tavily_key = getattr(settings, "tavily_api_key", None) if settings else None
    if tavily_key:
        try:
            snippets = _tavily(query, tavily_key, limit)
            if snippets:
                return ToolResult(
                    tool="web_search",
                    ok=True,
                    query=query,
                    summary=f"{len(snippets)} pages from Tavily.",
                    snippets=snippets,
                )
            errors.append("Tavily returned no pages.")
        except Exception as exc:
            errors.append(f"Tavily failed ({type(exc).__name__}).")
    try:
        snippets = _duckduckgo(query, limit)
    except Exception as exc:
        errors.append(f"DuckDuckGo failed ({type(exc).__name__}).")
        snippets = []
    if snippets:
        return ToolResult(
            tool="web_search",
            ok=True,
            query=query,
            summary=f"{len(snippets)} pages from DuckDuckGo.",
            snippets=snippets,
        )
    detail = " ".join(errors) or "No pages returned."
    return ToolResult(tool="web_search", ok=False, query=query, error=detail, summary=detail)
