import json
import sqlite3
from uuid import uuid4

from flask import current_app, g


PAGE_SIZE = 20
WATCH_LIMIT = 20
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
CREATE TABLE IF NOT EXISTS used_wallet_challenges (
    nonce TEXT PRIMARY KEY,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pro_invoices (
    reference TEXT PRIMARY KEY,
    wallet TEXT NOT NULL,
    recipient TEXT NOT NULL,
    raw_amount INTEGER NOT NULL,
    issued_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    signature TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS pro_memberships (
    wallet TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS watchlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT NOT NULL,
    address TEXT NOT NULL,
    label TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(owner, address)
);
CREATE TABLE IF NOT EXISTS watch_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    watch_id INTEGER NOT NULL,
    taken_at TEXT NOT NULL,
    status TEXT NOT NULL,
    sol TEXT,
    tokens TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS watch_snapshots__latest ON watch_snapshots (watch_id, taken_at DESC, id DESC);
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


def claim_wallet_challenge(nonce, expires_at, now):
    database = connection()
    with database:
        database.execute("DELETE FROM used_wallet_challenges WHERE expires_at <= ?", (now,))
        row = database.execute(
            "INSERT OR IGNORE INTO used_wallet_challenges (nonce, expires_at) VALUES (?, ?)",
            (nonce, expires_at),
        )
    return row.rowcount == 1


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


def watch_add(owner, address, label, created_at):
    database = connection()
    try:
        with database:
            database.execute(
                "INSERT INTO watchlist (owner, address, label, created_at) VALUES (?, ?, ?, ?)",
                (owner, address, label, created_at),
            )
    except sqlite3.IntegrityError:
        return False
    return True


def watch_count(owner):
    row = connection().execute("SELECT COUNT(*) AS total FROM watchlist WHERE owner = ?", (owner,)).fetchone()
    return row["total"]


def watch_rows(owner):
    return connection().execute(
        "SELECT id, address, label, created_at FROM watchlist WHERE owner = ? ORDER BY created_at DESC, id DESC",
        (owner,),
    ).fetchall()


def watch_get(owner, watch_id):
    return connection().execute(
        "SELECT id, address, label, created_at FROM watchlist WHERE owner = ? AND id = ?",
        (owner, watch_id),
    ).fetchone()


def watch_delete(owner, watch_id):
    database = connection()
    row = watch_get(owner, watch_id)
    if row is None:
        return False
    with database:
        database.execute("DELETE FROM watch_snapshots WHERE watch_id = ?", (watch_id,))
        database.execute("DELETE FROM watchlist WHERE owner = ? AND id = ?", (owner, watch_id))
    return True


def watch_snapshot(watch_id, taken_at, status, sol, tokens):
    database = connection()
    with database:
        database.execute(
            "INSERT INTO watch_snapshots (watch_id, taken_at, status, sol, tokens) VALUES (?, ?, ?, ?, ?)",
            (watch_id, taken_at, status, json.dumps(sol, ensure_ascii=False), json.dumps(tokens, ensure_ascii=False)),
        )


def watch_snapshots(owner, watch_id, limit=2):
    rows = connection().execute("""
        SELECT snapshots.taken_at, snapshots.status, snapshots.sol, snapshots.tokens
        FROM watch_snapshots AS snapshots
        JOIN watchlist AS watches ON watches.id = snapshots.watch_id
        WHERE watches.owner = ? AND snapshots.watch_id = ?
        ORDER BY snapshots.taken_at DESC, snapshots.id DESC LIMIT ?
    """, (owner, watch_id, limit)).fetchall()
    return [
        {
            "taken_at": row["taken_at"], "status": row["status"],
            "sol": json.loads(row["sol"]) if row["sol"] else None,
            "tokens": json.loads(row["tokens"]),
        }
        for row in rows
    ]
