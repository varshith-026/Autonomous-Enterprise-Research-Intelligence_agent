"""SQLite ledger, sessions, and the read-only query path."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.guardrails import validate_select
from app.schemas import Dossier, Snippet, ToolResult
from app.seed import REGULATIONS, VENDORS


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")

    def migrate(self) -> None:
        with self._lock:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS vendors (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    hq_country TEXT NOT NULL,
                    market TEXT NOT NULL,
                    segment TEXT NOT NULL,
                    api_focus TEXT NOT NULL,
                    pricing_model TEXT NOT NULL,
                    certifications TEXT NOT NULL,
                    website TEXT NOT NULL,
                    watch_rank INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS regulations (
                    id INTEGER PRIMARY KEY,
                    code TEXT NOT NULL,
                    jurisdiction TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    source_url TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    goal TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    dossier_json TEXT,
                    working_json TEXT NOT NULL DEFAULT '[]'
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                """
            )
            self._conn.commit()
        self._seed()

    def _seed(self) -> None:
        with self._lock:
            count = self._conn.execute("SELECT COUNT(*) AS n FROM vendors").fetchone()["n"]
            if count:
                return
            self._conn.executemany(
                """
                INSERT INTO vendors
                (name, hq_country, market, segment, api_focus, pricing_model, certifications, website, watch_rank)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                VENDORS,
            )
            self._conn.executemany(
                "INSERT INTO regulations (code, jurisdiction, summary, source_url) VALUES (?, ?, ?, ?)",
                REGULATIONS,
            )
            self._conn.commit()

    def start_session(self, goal: str, title: str, session_id: str | None) -> tuple[str, bool]:
        with self._lock:
            if session_id:
                row = self._conn.execute("SELECT id FROM sessions WHERE id = ?", (session_id,)).fetchone()
                if row:
                    turns = self._turns(session_id)
                    turns.append({"role": "user", "content": goal, "at": utcnow()})
                    self._write_turns(session_id, turns)
                    self._conn.execute(
                        "UPDATE sessions SET status = ? WHERE id = ?",
                        ("running", session_id),
                    )
                    self._conn.commit()
                    return session_id, True
            sid = uuid.uuid4().hex[:12]
            self._conn.execute(
                """
                INSERT INTO sessions (id, goal, title, status, created_at, working_json)
                VALUES (?, ?, ?, 'running', ?, '[]')
                """,
                (sid, goal, title, utcnow()),
            )
            self._conn.commit()
            return sid, False

    def _turns(self, session_id: str) -> list[dict]:
        row = self._conn.execute("SELECT working_json FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if not row or not row["working_json"]:
            return []
        return json.loads(row["working_json"])

    def _write_turns(self, session_id: str, turns: list[dict]) -> None:
        text = json.dumps(turns, ensure_ascii=False)
        while len(text) > 6000 and len(turns) > 2:
            turns.pop(0)
            text = json.dumps(turns, ensure_ascii=False)
        self._conn.execute("UPDATE sessions SET working_json = ? WHERE id = ?", (text, session_id))

    def add_turn(self, session_id: str, role: str, content: str) -> None:
        with self._lock:
            turns = self._turns(session_id)
            turns.append({"role": role, "content": content[:1500], "at": utcnow()})
            self._write_turns(session_id, turns)
            self._conn.commit()

    def window(self, session_id: str) -> str:
        with self._lock:
            turns = self._turns(session_id)
        lines = [f"{turn['role']}: {turn['content']}" for turn in turns[-12:]]
        return "\n".join(lines)

    def prior_summary(self, session_id: str) -> str | None:
        with self._lock:
            row = self._conn.execute("SELECT dossier_json FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if not row or not row["dossier_json"]:
            return None
        try:
            return json.loads(row["dossier_json"]).get("summary")
        except json.JSONDecodeError:
            return None

    def add_event(self, session_id: str, payload: dict) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO events (session_id, created_at, payload) VALUES (?, ?, ?)",
                (session_id, utcnow(), json.dumps(payload, ensure_ascii=False)),
            )
            self._conn.commit()

    def save_dossier(self, session_id: str, dossier: Dossier) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE sessions SET dossier_json = ?, status = 'complete' WHERE id = ?",
                (dossier.model_dump_json(), session_id),
            )
            self._conn.commit()

    def mark_status(self, session_id: str, status: str) -> None:
        with self._lock:
            self._conn.execute("UPDATE sessions SET status = ? WHERE id = ?", (status, session_id))
            self._conn.commit()

    def list_sessions(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, title, goal, status, created_at FROM sessions ORDER BY created_at DESC LIMIT 40"
            ).fetchall()
        return [dict(row) for row in rows]

    def get_session(self, session_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            if not row:
                return None
            events = self._conn.execute(
                "SELECT payload FROM events WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
        dossier = json.loads(row["dossier_json"]) if row["dossier_json"] else None
        return {
            "id": row["id"],
            "title": row["title"],
            "goal": row["goal"],
            "status": row["status"],
            "created_at": row["created_at"],
            "dossier": dossier,
            "events": [json.loads(item["payload"]) for item in events],
        }


def run_sql(sql: str, db_path: Path) -> ToolResult:
    try:
        safe = validate_select(sql)
    except ValueError as exc:
        return ToolResult(tool="sql_query", ok=False, query=sql, error=str(exc))
    try:
        conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error:
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA query_only = ON")
    conn.row_factory = sqlite3.Row
    try:
        cursor = conn.execute(safe)
        columns = [col[0] for col in cursor.description or []]
        rows = cursor.fetchmany(50)
    except sqlite3.Error as exc:
        return ToolResult(tool="sql_query", ok=False, query=safe, error=str(exc))
    finally:
        conn.close()
    snippets: list[Snippet] = []
    for row in rows:
        mapped = {col: row[col] for col in columns}
        title = str(mapped.get("name") or mapped.get("code") or "Ledger row")
        if mapped.get("name"):
            text = (
                f"{mapped['name']} is based in {mapped.get('hq_country')}. "
                f"Segment: {mapped.get('segment')}. Focus: {mapped.get('api_focus')}. "
                f"Pricing note: {mapped.get('pricing_model')} "
                f"Compliance note: {mapped.get('certifications')}"
            )
        elif mapped.get("code") and mapped.get("summary"):
            text = f"{mapped['code']} ({mapped.get('jurisdiction')}): {mapped['summary']}"
        else:
            text = "; ".join(f"{col}: {mapped[col]}" for col in columns if mapped[col] not in (None, ""))
        url = mapped.get("website") or mapped.get("source_url")
        snippets.append(Snippet(title=title, text=text, url=url, kind="ledger"))
    summary = f"{len(snippets)} ledger row{'s' if len(snippets) != 1 else ''}."
    return ToolResult(tool="sql_query", ok=True, query=safe, summary=summary, snippets=snippets)
