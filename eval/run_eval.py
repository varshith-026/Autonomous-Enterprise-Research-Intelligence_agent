"""Run the desk on the golden set and write eval/REPORT.md."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import Settings
from app.main import Desk
from app.schemas import Snippet, ToolResult
from eval.metrics import deepeval_style, judge


def _stub_web(query, settings=None, limit=4):
    return ToolResult(
        tool="web_search",
        ok=True,
        query=query,
        summary="1 fixture page.",
        snippets=[
            Snippet(
                title="TrueLayer",
                text="TrueLayer is a UK open-banking API vendor. Pricing is commercial; confirm the live page. Security claims belong on the trust centre.",
                url="https://truelayer.com",
                kind="web",
            ),
            Snippet(
                title="EUR-Lex DORA",
                text="Regulation (EU) 2022/2554 on digital operational resilience applies from 17 January 2025. GDPR still governs personal data.",
                url="https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32022R2554",
                kind="web",
            ),
        ],
    )


def main() -> int:
    dataset = json.loads((ROOT / "eval" / "dataset.json").read_text(encoding="utf-8"))
    import app.tools.web_search as web_search

    web_search.search_web = _stub_web
    desk = Desk(Settings.load())
    rows = []
    for case in dataset["cases"]:
        dossier = None
        for event in desk.agent.stream(case["goal"]):
            if event.type == "dossier":
                dossier = event.dossier.model_dump()
        if not dossier:
            rows.append({"id": case["id"], "error": "no dossier"})
            continue
        scores = judge(case["goal"], dossier)
        wrap = deepeval_style(scores)
        missing = [token for token in case.get("must_mention") or [] if token.lower() not in json.dumps(dossier).lower()]
        rows.append(
            {
                "id": case["id"],
                "goal": case["goal"],
                "scores": scores,
                "judge": wrap,
                "missing": missing,
                "title": dossier.get("title"),
            }
        )

    report = ["# Meridian evaluation report", "", "Metrics follow Ragas / DeepEval names: **Faithfulness** and **Answer Relevancy**.", ""]
    report.append("| Case | Faithfulness | Answer relevance | Pass | Notes |")
    report.append("| --- | ---: | ---: | --- | --- |")
    passed = 0
    for row in rows:
        if "error" in row:
            report.append(f"| {row['id']} | — | — | no | {row['error']} |")
            continue
        ok = row["judge"]["pass"] and not row["missing"]
        passed += int(ok)
        note = ", ".join(row["missing"]) or "—"
        s = row["scores"]
        report.append(f"| {row['id']} | {s['faithfulness']:.3f} | {s['answer_relevance']:.3f} | {'yes' if ok else 'no'} | {note} |")
    report += [
        "",
        f"Cases passed: **{passed}/{len(rows)}**.",
        "",
        "## Method",
        "",
        "- Faithfulness: token overlap between each finding and its cited excerpts. Unsupported currency figures are penalised.",
        "- Answer relevancy: overlap between goal tokens and the dossier body.",
        "- Optional DeepEval / Ragas can be layered on the same traces with `pip install -r requirements-ml.txt` when an LLM judge key is available.",
        "",
        "## Traces",
        "",
        "```json",
        json.dumps([{k: v for k, v in row.items() if k != "goal"} for row in rows], indent=2),
        "```",
        "",
    ]
    out = ROOT / "eval" / "REPORT.md"
    out.write_text("\n".join(report), encoding="utf-8")
    print(out.read_text(encoding="utf-8"))
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
