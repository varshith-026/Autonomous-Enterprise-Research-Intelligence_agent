from app.agent.policy import build_plan, mentioned_vendors
from app.agent.synthesize import synthesize
from app.agent.llm import LLM
from app.schemas import Snippet, ToolResult


def test_plan_uses_three_tools():
    plan = build_plan("Analyze competitor pricing and security compliance across top 3 European fintech APIs")
    tools = {step.tool for step in plan.steps}
    assert {"vector_search", "sql_query", "web_search", "finish"} <= tools


def test_named_vendors():
    names = mentioned_vendors("Compare TrueLayer and Yapily")
    assert names == ["TrueLayer", "Yapily"]


def test_synthesize_cites_sources():
    results = [
        ToolResult(
            tool="vector_search",
            ok=True,
            query="dora",
            snippets=[
                Snippet(
                    title="DORA note",
                    text="DORA applies from 17 January 2025 to ICT third-party providers used by financial entities.",
                    chunk_id="dora-000",
                    kind="library",
                )
            ],
        )
    ]
    from app.agent.policy import build_plan

    dossier = synthesize("Summarise DORA for API vendors", build_plan("Summarise DORA for API vendors"), results, LLM(None, "", ""), "")
    assert dossier.findings
    assert dossier.citations
    assert dossier.findings[0].citation_ids
