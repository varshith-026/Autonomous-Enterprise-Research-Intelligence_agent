"""Plan-and-solve loop with a bounded tool budget and self-correction."""

from __future__ import annotations

from collections.abc import Iterator

from app.agent.llm import LLM
from app.agent.policy import build_plan, names_from_snippets, queries_for_new_entities
from app.agent.synthesize import synthesize
from app.db import Database
from app.guardrails import screen_goal
from app.schemas import PlanStep, Snippet, StreamEvent, ToolResult
from app.tools.registry import ToolRegistry


class ResearchAgent:
    def __init__(self, settings, database: Database, tools: ToolRegistry, store):
        self.settings = settings
        self.database = database
        self.tools = tools
        self.store = store

    def stream(self, goal: str, session_id: str | None = None, llm: LLM | None = None) -> Iterator[StreamEvent]:
        goal = " ".join(goal.split())
        decision = screen_goal(goal)
        title = goal if len(goal) <= 88 else goal[:85].rsplit(" ", 1)[0] + "…"
        sid, continued = self.database.start_session(goal, title, session_id)
        if not decision.allowed:
            self.database.mark_status(sid, "refused")
            event = StreamEvent(type="error", text=decision.reason, session_id=sid)
            self.database.add_event(sid, event.model_dump())
            yield event
            yield StreamEvent(type="done", session_id=sid)
            return

        llm = llm or LLM(None, "", "")
        prior = self.database.prior_summary(sid) if continued else None
        opening = StreamEvent(
            type="thought",
            text="Reading the brief and separating what has to be looked up from what would be a guess.",
            session_id=sid,
        )
        self._keep(sid, opening)
        yield opening

        plan = build_plan(goal)
        if llm.enabled:
            revised = llm.revise_plan(goal, plan, self.database.window(sid))
            if revised:
                plan = revised
        planned = StreamEvent(type="plan", plan=plan, session_id=sid, text=plan.rationale)
        self._keep(sid, planned)
        yield planned

        results: list[ToolResult] = []
        if prior:
            results.append(
                ToolResult(
                    tool="memory",
                    ok=True,
                    query="prior dossier",
                    summary="Loaded the previous brief in this investigation.",
                    snippets=[
                        Snippet(
                            title="Prior dossier",
                            text=prior,
                            chunk_id=sid,
                            kind="memory",
                        )
                    ],
                )
            )

        queue = [step for step in plan.steps if step.tool != "finish"]
        seen: set[tuple] = set()
        steps_run = 0
        expanded = False
        max_steps = self.settings.max_steps

        while queue and steps_run < max_steps:
            step = queue.pop(0)
            signature = (step.tool, step.detail, step.sql)
            if signature in seen:
                continue
            seen.add(signature)
            yield StreamEvent(
                type="tool_start",
                tool=step.tool,
                step_id=step.id,
                text=step.sql or step.detail,
                session_id=sid,
            )
            result = self.tools.run(step, settings=self.settings)
            result, notices = self._recover(step, result, goal, seen, sid)
            for extra in notices:
                self._keep(sid, extra)
                yield extra
            steps_run += 1
            results.append(result)
            ended = StreamEvent(type="tool_end", tool=step.tool, step_id=step.id, result=result, session_id=sid)
            self._keep(sid, ended)
            yield ended
            self.database.add_turn(sid, "tool", f"{step.tool}: {result.summary or result.error or ''}")

            if step.tool == "sql_query" and result.ok and not expanded:
                expanded = True
                extras = queries_for_new_entities(goal, names_from_snippets(result.snippets))
                added = False
                insert_at = 0
                for query in extras:
                    if ("web_search", query, None) in seen:
                        continue
                    if steps_run + len(queue) >= max_steps:
                        break
                    new_step = PlanStep(
                        id=f"x{insert_at + 1}-{query[:8].replace(' ', '')}",
                        title=f"Check the open web for {query}",
                        tool="web_search",
                        detail=query,
                    )
                    queue.insert(insert_at, new_step)
                    plan.steps.append(new_step)
                    insert_at += 1
                    added = True
                if added:
                    update = StreamEvent(
                        type="plan",
                        plan=plan,
                        text="The ledger named parties that were not in the original brief. Adding source checks.",
                        session_id=sid,
                    )
                    self._keep(sid, update)
                    yield update

        closing = StreamEvent(
            type="thought",
            text="Writing the dossier from retrieved sources and leaving unsupported figures out.",
            session_id=sid,
        )
        self._keep(sid, closing)
        yield closing

        dossier = synthesize(goal, plan, results, llm, self.database.window(sid))
        self.database.save_dossier(sid, dossier)
        self._remember(sid, dossier)
        for offset in range(0, len(dossier.summary), 48):
            token = StreamEvent(type="token", text=dossier.summary[offset : offset + 48], session_id=sid)
            yield token
        filed = StreamEvent(type="dossier", dossier=dossier, session_id=sid)
        self._keep(sid, filed)
        yield filed
        yield StreamEvent(type="done", session_id=sid)

    def _recover(
        self,
        step: PlanStep,
        result: ToolResult,
        goal: str,
        seen: set[tuple],
        session_id: str,
    ) -> tuple[ToolResult, list[StreamEvent]]:
        """Retry a failed web search with a shorter query, and a bad model SQL with the desk query."""
        if result.ok or step.tool not in {"web_search", "sql_query"}:
            return result, []
        if step.tool == "web_search":
            short = " ".join(step.detail.split()[:6])
            if not short or short == step.detail or ("web_search", short, None) in seen:
                return result, []
            seen.add(("web_search", short, None))
            notice = StreamEvent(
                type="warning",
                text=f"Web search failed ({result.error or 'no pages'}). Retrying a shorter query.",
                session_id=session_id,
            )
            retried = self.tools.run(
                PlanStep(id=step.id, title=step.title, tool="web_search", detail=short),
                settings=self.settings,
            )
            return (retried if retried.ok else result), [notice]
        from app.agent.policy import REGULATION_SQL, VENDOR_SQL

        fallback = REGULATION_SQL if "regulation" in (step.detail or "").lower() else VENDOR_SQL
        if step.sql and " ".join(step.sql.split()) == " ".join(fallback.split()):
            return result, []
        notice = StreamEvent(
            type="warning",
            text="The ledger query was rejected. Running the desk query instead.",
            session_id=session_id,
        )
        retried = self.tools.run(
            PlanStep(id=step.id, title=step.title, tool="sql_query", detail=step.detail, sql=fallback),
            settings=self.settings,
        )
        return (retried if retried.ok else result), [notice]

    def _keep(self, session_id: str, event: StreamEvent) -> None:
        payload = event.model_dump()
        if event.type == "token":
            return
        self.database.add_event(session_id, payload)

    def _remember(self, session_id: str, dossier) -> None:
        items = []
        for finding in dossier.findings[:6]:
            items.append(
                {
                    "id": f"mem-{session_id}-{len(items):02d}",
                    "title": f"Finding · {dossier.title[:60]}",
                    "text": finding.statement,
                    "source": session_id,
                    "url": None,
                    "kind": "memory",
                }
            )
        if items:
            try:
                self.store.add_many(items)
            except Exception:
                return
