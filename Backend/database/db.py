import json
import os
import sqlite3
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("DATABASE_PATH", "./social_agent.db")

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id TEXT,
    file_name TEXT,
    instruction TEXT,
    linkedin TEXT,
    twitter TEXT,
    instagram TEXT,
    facebook TEXT,
    status TEXT DEFAULT 'pending',
    scheduled_time TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


class DatabaseError(Exception):
    """Raised when database operations fail."""


def _get_connection() -> sqlite3.Connection:
    try:
        db_path = Path(DB_PATH)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(db_path), check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection
    except sqlite3.Error as exc:
        raise DatabaseError(f"Failed to connect to database: {exc}") from exc


def init_db() -> None:
    try:
        with _get_connection() as connection:
            connection.execute(CREATE_TABLE_SQL)
            connection.commit()
    except sqlite3.Error as exc:
        raise DatabaseError(f"Failed to initialize database: {exc}") from exc


def _row_to_dict(row: sqlite3.Row) -> dict:
    data = dict(row)
    twitter_raw = data.get("twitter")
    if twitter_raw:
        try:
            data["twitter"] = json.loads(twitter_raw)
        except json.JSONDecodeError:
            data["twitter"] = twitter_raw
    else:
        data["twitter"] = []
    return data


def save_post(file_id: str, file_name: str, instruction: str, content: dict) -> int:
    try:
        twitter_json = json.dumps(content.get("twitter", []))
        with _get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO posts (
                    file_id, file_name, instruction,
                    linkedin, twitter, instagram, facebook, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')
                """,
                (
                    file_id,
                    file_name,
                    instruction,
                    content.get("linkedin", ""),
                    twitter_json,
                    content.get("instagram", ""),
                    content.get("facebook", ""),
                ),
            )
            connection.commit()
            return int(cursor.lastrowid)
    except sqlite3.Error as exc:
        raise DatabaseError(f"Failed to save post: {exc}") from exc


def get_all_posts() -> list[dict]:
    try:
        with _get_connection() as connection:
            rows = connection.execute(
                "SELECT * FROM posts ORDER BY created_at DESC"
            ).fetchall()
        return [_row_to_dict(row) for row in rows]
    except sqlite3.Error as exc:
        raise DatabaseError(f"Failed to fetch posts: {exc}") from exc


def get_post(post_id: int) -> dict | None:
    try:
        with _get_connection() as connection:
            row = connection.execute(
                "SELECT * FROM posts WHERE id = ?", (post_id,)
            ).fetchone()
        if row is None:
            return None
        return _row_to_dict(row)
    except sqlite3.Error as exc:
        raise DatabaseError(f"Failed to fetch post: {exc}") from exc


def update_post(post_id: int, updates_dict: dict) -> dict | None:
    allowed_fields = {
        "file_id",
        "file_name",
        "instruction",
        "linkedin",
        "twitter",
        "instagram",
        "facebook",
        "status",
        "scheduled_time",
    }

    try:
        filtered = {}
        for key, value in updates_dict.items():
            if key not in allowed_fields:
                continue
            if key == "twitter" and isinstance(value, list):
                filtered[key] = json.dumps(value)
            else:
                filtered[key] = value

        if not filtered:
            return get_post(post_id)

        set_clause = ", ".join(f"{field} = ?" for field in filtered)
        values = list(filtered.values()) + [post_id]

        with _get_connection() as connection:
            cursor = connection.execute(
                f"UPDATE posts SET {set_clause} WHERE id = ?",
                values,
            )
            connection.commit()
            if cursor.rowcount == 0:
                return None
        return get_post(post_id)
    except sqlite3.Error as exc:
        raise DatabaseError(f"Failed to update post: {exc}") from exc


def update_status(post_id: int, status: str) -> dict | None:
    """Update only the status column for a post. Returns updated post or None if not found."""
    try:
        try:
            post_id = int(post_id)
        except (TypeError, ValueError) as exc:
            raise DatabaseError("post_id must be an integer") from exc

        if post_id < 1:
            raise DatabaseError("post_id must be a positive integer")

        if status is None or not str(status).strip():
            raise DatabaseError("status must be a non-empty string")

        status_value = str(status).strip().lower()

        with _get_connection() as connection:
            cursor = connection.execute(
                "UPDATE posts SET status = ? WHERE id = ?",
                (status_value, post_id),
            )
            connection.commit()
            if cursor.rowcount == 0:
                return None

        return get_post(post_id)
    except DatabaseError:
        raise
    except sqlite3.Error as exc:
        raise DatabaseError(f"Failed to update status: {exc}") from exc
    except Exception as exc:
        raise DatabaseError(f"Failed to update status: {exc}") from exc


def delete_post(post_id: int) -> bool:
    try:
        with _get_connection() as connection:
            cursor = connection.execute(
                "DELETE FROM posts WHERE id = ?", (post_id,)
            )
            connection.commit()
            return cursor.rowcount > 0
    except sqlite3.Error as exc:
        raise DatabaseError(f"Failed to delete post: {exc}") from exc


def check_connection() -> bool:
    try:
        with _get_connection() as connection:
            connection.execute("SELECT 1").fetchone()
        return True
    except Exception:
        return False
