import json
import sqlite3
from uuid import uuid4

from flask import current_app, g


PAGE_SIZE = 20
SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    mode TEXT NOT NULL CHECK(mode IN ('real', 'demo')),
    mint TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    name TEXT,
    symbol TEXT,
    body TEXT NOT NULL CHECK(json_extract(body, '$.mode') IS mode)
);
CREATE INDEX IF NOT EXISTS reports__history ON reports (created_at DESC, id DESC);
"""


def connection():
    if "database" not in g:
        g.database = sqlite3.connect(current_app.config["DATABASE"], timeout=5)
        g.database.row_factory = sqlite3.Row
    return g.database


def init_app(app):
    @app.teardown_appcontext
    def close_db(_error):
        database = g.pop("database", None)
        if database is not None:
            database.close()

    with app.app_context():
        database = connection()
        database.execute("PRAGMA journal_mode=WAL")
        database.executescript(SCHEMA)


def store(report):
    report = {**report, "id": str(uuid4())}
    database = connection()
    with database:
        database.execute("""
            INSERT INTO reports (id, mode, mint, created_at, status, name, symbol, body)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            report["id"], report["mode"], report["mint"], report["created_at"], report["status"],
            report["metrics"].get("name", {}).get("value"), report["metrics"].get("symbol", {}).get("value"),
            json.dumps(report, ensure_ascii=False, allow_nan=False),
        ))
    return report["id"]


def load(report_id):
    row = connection().execute("SELECT body FROM reports WHERE id = ?", (str(report_id),)).fetchone()
    return json.loads(row["body"]) if row else None


def history(page):
    rows = connection().execute("""
        SELECT id, mode, mint, created_at, status, name, symbol FROM reports
        ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?
    """, (PAGE_SIZE + 1, (page - 1) * PAGE_SIZE)).fetchall()
    return rows[:PAGE_SIZE], len(rows) > PAGE_SIZE
