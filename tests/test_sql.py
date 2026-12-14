from pathlib import Path

from app.db import Database, run_sql


def test_readonly_ledger(tmp_path: Path):
    db = Database(tmp_path / "intel.db")
    db.migrate()
    result = run_sql("SELECT name, hq_country FROM vendors ORDER BY watch_rank LIMIT 3", db.path)
    assert result.ok
    assert len(result.snippets) == 3
    assert result.snippets[0].kind == "ledger"


def test_injection_blocked(tmp_path: Path):
    db = Database(tmp_path / "intel.db")
    db.migrate()
    result = run_sql("SELECT name FROM vendors; DROP TABLE vendors", db.path)
    assert result.ok is False
