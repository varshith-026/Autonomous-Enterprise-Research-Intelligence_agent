"""Optional OpenAI-compatible analyst. The desk runs without it."""

from __future__ import annotations

import json
import logging
import re

import httpx

from app.agent.prompts import DOSSIER_INSTRUCTION, PLAN_INSTRUCTION, SYSTEM_PROMPT
from app.schemas import Plan, PlanStep

log = logging.getLogger("meridian.llm")


class LLM:
    def __init__(self, api_key: str | None, base_url: str, model: str):
        self.api_key = (api_key or "").strip() or None
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.model = model or "gpt-4o-mini"
        self.enabled = bool(self.api_key)

    def complete(self, user: str) -> dict | None:
        if not self.enabled:
            return None
        url = self.base_url if self.base_url.endswith("/chat/completions") else f"{self.base_url}/chat/completions"
        try:
            response = httpx.post(
                url,
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user},
                    ],
                },
                timeout=60,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        except Exception as exc:
            log.warning("model call failed: %s", type(exc).__name__)
            return None
        return _parse_json(content)

    def revise_plan(self, goal: str, draft: Plan, window: str) -> Plan | None:
        payload = self.complete(
            f"{PLAN_INSTRUCTION}\n\nGoal:\n{goal}\n\nWorking memory:\n{window or '(empty)'}\n\nDraft:\n{draft.model_dump_json()}"
        )
        if not payload or "steps" not in payload:
            return None
        steps: list[PlanStep] = []
        for index, raw in enumerate(payload.get("steps") or [], start=1):
            tool = str(raw.get("tool") or "")
            if tool not in {"vector_search", "sql_query", "web_search"}:
                continue
            steps.append(
                PlanStep(
                    id=f"m{index}",
                    title=str(raw.get("title") or tool)[:160],
                    tool=tool,
                    detail=str(raw.get("detail") or "")[:500],
                    sql=(str(raw["sql"])[:1500] if raw.get("sql") else None),
                )
            )
        if not steps:
            return None
        steps.append(PlanStep(id="m-finish", title="Compile a cited dossier", tool="finish"))
        return Plan(goal=goal, rationale=str(payload.get("rationale") or draft.rationale)[:600], steps=steps)


def _parse_json(text: str) -> dict | None:
    if not text:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return data if isinstance(data, dict) else None
