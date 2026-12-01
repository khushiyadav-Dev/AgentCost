"""SQLite storage for every LLM call that passes through the gateway."""

import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

DB_PATH = os.getenv("AGENTCOST_DB", "agentcost.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    ts               TEXT    NOT NULL,          -- ISO timestamp (UTC)
    agent            TEXT    NOT NULL,          -- which agent made the call
    user_id          TEXT    NOT NULL,          -- who it was for
    task             TEXT    NOT NULL,          -- feature / task label
    model            TEXT    NOT NULL,
    prompt_tokens    INTEGER NOT NULL,
    completion_tokens INTEGER NOT NULL,
    cost_usd         REAL    NOT NULL,
    latency_ms       INTEGER NOT NULL DEFAULT 0,
    api_key          TEXT    NOT NULL DEFAULT 'open'   -- which key sent it
);
CREATE INDEX IF NOT EXISTS idx_calls_ts    ON calls(ts);
CREATE INDEX IF NOT EXISTS idx_calls_agent ON calls(agent);
CREATE INDEX IF NOT EXISTS idx_calls_user  ON calls(user_id);

CREATE TABLE IF NOT EXISTS api_keys (
    key         TEXT PRIMARY KEY,
    label       TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    last_used   TEXT,
    calls       INTEGER NOT NULL DEFAULT 0,
    active      INTEGER NOT NULL DEFAULT 1
);
"""


@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with db() as conn:
        conn.executescript(SCHEMA)
        # migrate older databases that predate the api_key column
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(calls)")}
        if "api_key" not in cols:
            conn.execute("ALTER TABLE calls ADD COLUMN api_key TEXT NOT NULL DEFAULT 'open'")


# ------------------------------------------------------------------ writes
def insert_call(row: dict):
    with db() as conn:
        conn.execute(
            """INSERT INTO calls
               (ts, agent, user_id, task, model, prompt_tokens, completion_tokens,
                cost_usd, latency_ms, api_key)
               VALUES (:ts, :agent, :user_id, :task, :model, :prompt_tokens,
                       :completion_tokens, :cost_usd, :latency_ms, :api_key)""",
            row,
        )


# ------------------------------------------------------------------ totals
def totals() -> dict:
    with db() as conn:
        row = conn.execute(
            """SELECT COUNT(*) AS calls,
                      COALESCE(SUM(cost_usd), 0) AS spend,
                      COALESCE(SUM(prompt_tokens + completion_tokens), 0) AS tokens
               FROM calls"""
        ).fetchone()
        today = conn.execute(
            """SELECT COALESCE(SUM(cost_usd), 0) AS spend
               FROM calls WHERE substr(ts, 1, 10) = date('now')"""
        ).fetchone()
    return {"calls": row["calls"], "spend": row["spend"],
            "tokens": row["tokens"], "today": today["spend"]}


def breakdown(column: str, limit: int = 12) -> list:
    """Spend grouped by agent / task / user / model / api_key."""
    assert column in {"agent", "task", "user_id", "model", "api_key"}
    with db() as conn:
        rows = conn.execute(
            f"""SELECT {column} AS name,
                       COUNT(*)              AS calls,
                       SUM(cost_usd)         AS spend,
                       SUM(prompt_tokens + completion_tokens) AS tokens
                FROM calls
                GROUP BY {column}
                ORDER BY spend DESC
                LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def by_user(limit: int = 25) -> list:
    """Per-user spend, newest heavy spenders first."""
    with db() as conn:
        rows = conn.execute(
            """SELECT user_id AS name,
                      COUNT(*) AS calls,
                      SUM(cost_usd) AS spend,
                      SUM(prompt_tokens + completion_tokens) AS tokens,
                      MAX(ts) AS last_seen
               FROM calls
               GROUP BY user_id
               ORDER BY spend DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def user_detail(user_id: str) -> dict:
    with db() as conn:
        head = conn.execute(
            """SELECT COUNT(*) AS calls,
                      COALESCE(SUM(cost_usd), 0) AS spend,
                      COALESCE(SUM(prompt_tokens + completion_tokens), 0) AS tokens,
                      MIN(ts) AS first_seen, MAX(ts) AS last_seen
               FROM calls WHERE user_id = ?""",
            (user_id,),
        ).fetchone()
        agents = conn.execute(
            """SELECT agent AS name, COUNT(*) AS calls, SUM(cost_usd) AS spend
               FROM calls WHERE user_id = ? GROUP BY agent ORDER BY spend DESC""",
            (user_id,),
        ).fetchall()
        tasks = conn.execute(
            """SELECT task AS name, COUNT(*) AS calls, SUM(cost_usd) AS spend
               FROM calls WHERE user_id = ? GROUP BY task ORDER BY spend DESC""",
            (user_id,),
        ).fetchall()
        recent = conn.execute(
            """SELECT * FROM calls WHERE user_id = ? ORDER BY id DESC LIMIT 20""",
            (user_id,),
        ).fetchall()
    return {"head": dict(head), "agents": [dict(r) for r in agents],
            "tasks": [dict(r) for r in tasks], "recent": [dict(r) for r in recent]}


def recent(limit: int = 15) -> list:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM calls ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def daily(days: int = 14) -> list:
    with db() as conn:
        rows = conn.execute(
            """SELECT substr(ts, 1, 10) AS day, SUM(cost_usd) AS spend
               FROM calls
               GROUP BY day
               ORDER BY day DESC
               LIMIT ?""",
            (days,),
        ).fetchall()
    return list(reversed([dict(r) for r in rows]))


def all_calls(limit: int = 100000) -> list:
    with db() as conn:
        rows = conn.execute(
            """SELECT id, ts, agent, user_id, task, model, prompt_tokens,
                      completion_tokens, cost_usd, latency_ms, api_key
               FROM calls ORDER BY id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------ api keys
def create_key(label: str) -> str:
    key = "ac_" + secrets.token_hex(16)
    with db() as conn:
        conn.execute(
            "INSERT INTO api_keys (key, label, created_at, active) VALUES (?,?,?,1)",
            (key, label.strip() or "unnamed", datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
    return key


def list_keys() -> list:
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM api_keys ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_key(key: str):
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM api_keys WHERE key = ? AND active = 1", (key,)
        ).fetchone()
    return dict(row) if row else None


def revoke_key(key: str):
    with db() as conn:
        conn.execute("UPDATE api_keys SET active = 0 WHERE key = ?", (key,))


def touch_key(key: str):
    with db() as conn:
        conn.execute(
            "UPDATE api_keys SET last_used = ?, calls = calls + 1 WHERE key = ?",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), key),
        )
