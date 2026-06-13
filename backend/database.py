import os
import sqlite3
from pathlib import Path

_default_path = Path(__file__).resolve().parent / "words.db"
DB_PATH = Path(os.getenv("DB_PATH", str(_default_path)))


def _get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    connection = _get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS words (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word TEXT,
                definition TEXT,
                synonyms TEXT,
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.commit()
    finally:
        connection.close()


def add_word(word: str, definition: str, synonyms: str) -> None:
    connection = _get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO words (word, definition, synonyms)
            VALUES (?, ?, ?)
            """,
            (word, definition, synonyms),
        )
        connection.commit()
    finally:
        connection.close()


def get_recent_words(limit: int) -> list[dict]:
    connection = _get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id, word, definition, synonyms, timestamp
            FROM words
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def get_random_word() -> dict | None:
    connection = _get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id, word, definition, synonyms, timestamp
            FROM words
            ORDER BY RANDOM()
            LIMIT 1
            """
        )
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def get_word_count() -> int:
    connection = _get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM words")
        row = cursor.fetchone()
        return int(row[0]) if row else 0
    finally:
        connection.close()


def get_today_count() -> int:
    connection = _get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM words
            WHERE DATE(timestamp) = DATE('now', 'localtime')
            """
        )
        row = cursor.fetchone()
        return int(row[0]) if row else 0
    finally:
        connection.close()


def delete_word(word_id: int) -> bool:
    connection = _get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("DELETE FROM words WHERE id = ?", (word_id,))
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()


def get_random_definitions(exclude_word: str, count: int) -> list[str]:
    connection = _get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT definition
            FROM words
            WHERE word != ? AND TRIM(COALESCE(definition, '')) != ''
            ORDER BY RANDOM()
            LIMIT ?
            """,
            (exclude_word, count),
        )
        rows = cursor.fetchall()
        return [row["definition"] for row in rows]
    finally:
        connection.close()
