"""Async FastAPI desk: SSE investigations, library ingest, and the console UI."""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.agent.llm import LLM
from app.agent.loop import ResearchAgent
from app.config import ROOT, Settings
from app.db import Database, run_sql
from app.guardrails import screen_goal, validate_select
from app.rag.ingest import chunks_for, read_document, slugify
from app.rag.store import make_store
from app.schemas import InvestigationRequest, SearchRequest, SqlRequest
from app.tools.registry import ToolRegistry

log = logging.getLogger("meridian")
STATIC = ROOT / "static"
CORPUS = ROOT / "corpus"


class Desk:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.database = Database(settings.data_dir / "intel.db")
        self.database.migrate()
        self.store = make_store(
            settings.data_dir / "vectors",
            settings.embeddings,
            settings.openai_api_key,
            settings.openai_base_url,
        )
        self.tools = ToolRegistry(self.store, self.database.path)
        self.agent = ResearchAgent(settings, self.database, self.tools, self.store)
        self.ensure_corpus()

    def ensure_corpus(self) -> None:
        if self.store.items:
            return
        folder = self.settings.corpus_dir if self.settings.corpus_dir.exists() else CORPUS
        if not folder.exists():
            return
        batch: list[dict] = []
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() not in {".md", ".markdown", ".html", ".htm", ".txt", ".pdf"}:
                continue
            try:
                text = read_document(path)
            except Exception as exc:
                log.warning("skipping %s: %s", path.name, exc)
                continue
            if not text.strip():
                continue
            batch.extend(
                chunks_for(
                    slugify(path.name),
                    path.stem.replace("-", " ").title(),
                    text,
                    path.name,
                    url=f"library://{path.name}",
                    kind="library",
                )
            )
        if batch:
            self.store.add_many(batch)


desk: Desk | None = None


def get_desk() -> Desk:
    if desk is None:
        raise RuntimeError("Desk is not initialised.")
    return desk


@asynccontextmanager
async def lifespan(app: FastAPI):
    global desk
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    desk = Desk(Settings.load())
    log.info(
        "Meridian ready · %s library passages · embedder %s",
        len(desk.store.items),
        desk.store.embedder.name,
    )
    yield
    desk = None


def create_app() -> FastAPI:
    application = FastAPI(
        title="Meridian",
        description="Autonomous enterprise research desk. Streams a plan, tool traces, and a cited dossier.",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/health")
    def health():
        current = get_desk()
        return {
            "ok": True,
            "service": "meridian",
            "library": len(current.store.items),
            "embedder": current.store.embedder.name,
            "index": current.store.backend,
            "model": current.settings.model,
            "llm": bool(current.settings.openai_api_key),
        }

    @application.get("/api/stats")
    def stats():
        current = get_desk()
        return {
            "library": len(current.store.items),
            "sessions": len(current.database.list_sessions()),
            "embedder": current.store.embedder.name,
            "index": current.store.backend,
            "max_steps": current.settings.max_steps,
        }

    @application.get("/api/sessions")
    def list_sessions():
        return get_desk().database.list_sessions()

    @application.get("/api/sessions/{session_id}")
    def get_session(session_id: str):
        payload = get_desk().database.get_session(session_id)
        if not payload:
            raise HTTPException(404, "Unknown investigation.")
        return payload

    @application.post("/api/sql")
    def sql_query(body: SqlRequest):
        try:
            validate_select(body.sql)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return run_sql(body.sql, get_desk().database.path)

    @application.post("/api/search")
    def library_search(body: SearchRequest):
        hits = get_desk().store.search(body.query, k=6)
        return {"query": body.query, "hits": hits}

    @application.post("/api/ingest")
    async def ingest(file: UploadFile = File(...)):
        current = get_desk()
        name = Path(file.filename or "upload.txt").name
        suffix = Path(name).suffix.lower()
        if suffix not in {".md", ".markdown", ".html", ".htm", ".txt", ".pdf"}:
            raise HTTPException(400, "Upload Markdown, HTML, text, or PDF.")
        raw = await file.read()
        if len(raw) > 4_000_000:
            raise HTTPException(400, "File is larger than 4 MB.")
        text = read_document(Path(name), raw)
        if not text.strip():
            raise HTTPException(400, "No extractable text.")
        items = chunks_for(slugify(name), Path(name).stem, text, name, url=f"library://{name}")
        current.store.add_many(items)
        return {"ok": True, "file": name, "chunks": len(items), "library": len(current.store.items)}

    @application.post("/api/investigate")
    async def investigate(body: InvestigationRequest):
        current = get_desk()
        decision = screen_goal(body.goal)
        if not decision.allowed:
            async def refused() -> AsyncIterator[str]:
                payload = {"type": "error", "text": decision.reason}
                yield f"event: error\ndata: {json.dumps(payload)}\n\n"
                yield "event: done\ndata: {}\n\n"

            return StreamingResponse(refused(), media_type="text/event-stream")

        settings = current.settings
        llm = LLM(
            body.api_key or settings.openai_api_key,
            body.base_url or settings.openai_base_url,
            body.model or settings.model,
        )

        async def events() -> AsyncIterator[str]:
            queue: asyncio.Queue = asyncio.Queue()
            loop = asyncio.get_running_loop()

            def produce() -> None:
                try:
                    for event in current.agent.stream(body.goal, body.session_id, llm):
                        loop.call_soon_threadsafe(queue.put_nowait, event)
                except Exception as exc:
                    loop.call_soon_threadsafe(queue.put_nowait, exc)
                finally:
                    loop.call_soon_threadsafe(queue.put_nowait, None)

            worker = asyncio.create_task(asyncio.to_thread(produce))
            try:
                while True:
                    item = await queue.get()
                    if item is None:
                        break
                    if isinstance(item, Exception):
                        payload = {"type": "error", "text": f"{type(item).__name__}: {item}"}
                        yield f"event: error\ndata: {json.dumps(payload)}\n\n"
                        break
                    data = item.model_dump(mode="json")
                    yield f"event: {item.type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
            finally:
                await worker

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    if STATIC.exists():
        application.mount("/assets", StaticFiles(directory=STATIC), name="assets")

        @application.get("/")
        def index():
            return FileResponse(STATIC / "index.html")

    return application


app = create_app()
