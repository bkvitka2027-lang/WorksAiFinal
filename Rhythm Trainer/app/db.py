import os
import sqlite3

DB_PATH = os.getenv("DB_PATH", "data.db")


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                exercise_id TEXT NOT NULL,
                accuracy REAL NOT NULL,
                time_signature TEXT NOT NULL,
                bpm INTEGER NOT NULL,
                duration_seconds REAL NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_session(session_id, exercise_id, accuracy, time_signature, bpm, duration_seconds, created_at):
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO sessions (session_id, exercise_id, accuracy, time_signature, bpm, duration_seconds, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (session_id, exercise_id, accuracy, time_signature, bpm, duration_seconds, created_at),
        )
        conn.commit()


def get_sessions(limit=20):
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT session_id, exercise_id, accuracy, time_signature, bpm, duration_seconds, created_at
            FROM sessions
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_recent_accuracies(limit=10):
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT accuracy
            FROM sessions
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [float(r["accuracy"]) for r in rows]