# Meridian

Autonomous enterprise research desk. A user files a complex goal. The agent drafts a plan, runs live web search, hybrid library retrieval, and read-only SQL, then streams a cited intelligence dossier.

The product runs **without an API key**. Optional OpenAI-compatible models and Tavily only upgrade the analyst and the search backend.

## Architecture

- **Plan-and-solve** loop with a bounded tool budget, failure retries, and a finish condition (`app/agent/loop.py`)
- **RAG**: Markdown / HTML / PDF ingest, recursive chunking, hashed or neural embeddings, hybrid BM25 + dense search (FAISS when installed)
- **Tools**: DuckDuckGo or Tavily web search, vector library search, SQLite ledger (`SELECT` only)
- **Guardrails**: goal screening, prompt-injection neutralization on untrusted text, Pydantic schemas, SQL allow-list
- **Serving**: FastAPI + Server-Sent Events for thoughts, tool traces, and tokens
- **Memory**: sliding working-memory window per session; findings written back into the vector store

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

```bash
curl -s http://127.0.0.1:8000/health
curl -N -H "Content-Type: application/json" \
  -d "{\"goal\":\"Analyze competitor pricing and security compliance across top 3 European fintech APIs\"}" \
  http://127.0.0.1:8000/api/investigate
```

Swagger: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

Optional `.env` keys are listed in `.env.example`. `MERIDIAN_EMBEDDINGS=sbert` or `openai` requires `requirements-ml.txt`.

## Tests and evaluation

```bash
pytest
python eval/run_eval.py
```

The eval report (`eval/REPORT.md`) scores **Faithfulness** and **Answer Relevancy** in the Ragas / DeepEval metric names. The default judge is deterministic so CI stays key-free. DeepEval and Ragas are extra dependencies for LLM-as-judge when you have a model key.

## Docker / EC2

```bash
docker compose up --build
```

EC2 notes and a systemd unit live in `deploy/`.
