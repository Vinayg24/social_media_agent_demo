import os
import sqlite3
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DB_PATH = os.getenv("DATABASE_PATH", "./social_agent.db")

CREATE_ANALYTICS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS post_analytics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER,
    platform TEXT,
    action TEXT,
    value INTEGER DEFAULT 0,
    recorded_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


class AnalyticsError(Exception):
    """Raised when analytics operations fail."""


def _get_connection() -> sqlite3.Connection:
    try:
        db_path = Path(DB_PATH)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(db_path), check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection
    except sqlite3.Error as exc:
        raise AnalyticsError(f"Failed to connect to database: {exc}") from exc


def init_analytics_db() -> None:
    try:
        with _get_connection() as connection:
            connection.execute(CREATE_ANALYTICS_TABLE_SQL)
            connection.commit()
    except sqlite3.Error as exc:
        raise AnalyticsError(f"Failed to initialize analytics table: {exc}") from exc


def record_action(
    post_id: int, platform: str, action: str, value: int = 1
) -> dict:
    try:
        post_id = int(post_id)
        platform = str(platform).strip().lower()
        action = str(action).strip().lower()
        value = int(value)

        if post_id < 1:
            raise AnalyticsError("post_id must be a positive integer")
        if not platform:
            raise AnalyticsError("platform is required")
        if not action:
            raise AnalyticsError("action is required")

        with _get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO post_analytics (post_id, platform, action, value)
                VALUES (?, ?, ?, ?)
                """,
                (post_id, platform, action, value),
            )
            connection.commit()
            record_id = int(cursor.lastrowid)

        return {
            "id": record_id,
            "post_id": post_id,
            "platform": platform,
            "action": action,
            "value": value,
        }
    except AnalyticsError:
        raise
    except (TypeError, ValueError) as exc:
        raise AnalyticsError(f"Invalid analytics input: {exc}") from exc
    except sqlite3.Error as exc:
        raise AnalyticsError(f"Failed to record action: {exc}") from exc


def get_post_analytics(post_id: int) -> dict:
    try:
        post_id = int(post_id)
        with _get_connection() as connection:
            rows = connection.execute(
                """
                SELECT platform, action, SUM(value) AS total, COUNT(*) AS events
                FROM post_analytics
                WHERE post_id = ?
                GROUP BY platform, action
                ORDER BY platform, action
                """,
                (post_id,),
            ).fetchall()

            events = connection.execute(
                """
                SELECT id, post_id, platform, action, value, recorded_at
                FROM post_analytics
                WHERE post_id = ?
                ORDER BY recorded_at DESC
                """,
                (post_id,),
            ).fetchall()

        summary = {}
        for row in rows:
            platform = row["platform"]
            if platform not in summary:
                summary[platform] = {}
            summary[platform][row["action"]] = {
                "total": row["total"],
                "events": row["events"],
            }

        return {
            "post_id": post_id,
            "summary": summary,
            "events": [dict(event) for event in events],
        }
    except sqlite3.Error as exc:
        raise AnalyticsError(f"Failed to fetch post analytics: {exc}") from exc


def get_platform_summary() -> dict:
    try:
        with _get_connection() as connection:
            rows = connection.execute(
                """
                SELECT platform, action, SUM(value) AS total
                FROM post_analytics
                GROUP BY platform, action
                ORDER BY platform
                """
            ).fetchall()

            published_rows = connection.execute(
                """
                SELECT platform, COUNT(*) AS count
                FROM post_analytics
                WHERE action = 'published'
                GROUP BY platform
                """
            ).fetchall()

        by_platform = {}
        for row in rows:
            platform = row["platform"]
            if platform not in by_platform:
                by_platform[platform] = {}
            by_platform[platform][row["action"]] = row["total"]

        published = {row["platform"]: row["count"] for row in published_rows}
        return {"by_platform": by_platform, "published_counts": published}
    except sqlite3.Error as exc:
        raise AnalyticsError(f"Failed to fetch platform summary: {exc}") from exc


def get_all_analytics() -> dict:
    try:
        with _get_connection() as connection:
            post_counts = connection.execute(
                """
                SELECT
                    COUNT(*) AS total_posts,
                    SUM(CASE WHEN status = 'published' THEN 1 ELSE 0 END) AS published_posts,
                    SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending_posts,
                    SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) AS approved_posts,
                    SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) AS rejected_posts,
                    SUM(CASE WHEN status = 'scheduled' THEN 1 ELSE 0 END) AS scheduled_posts
                FROM posts
                """
            ).fetchone()

            content_counts = connection.execute(
                """
                SELECT
                    SUM(CASE WHEN linkedin IS NOT NULL AND linkedin != '' THEN 1 ELSE 0 END) AS linkedin,
                    SUM(CASE WHEN twitter IS NOT NULL AND twitter != '' AND twitter != '[]' THEN 1 ELSE 0 END) AS twitter,
                    SUM(CASE WHEN instagram IS NOT NULL AND instagram != '' THEN 1 ELSE 0 END) AS instagram,
                    SUM(CASE WHEN facebook IS NOT NULL AND facebook != '' THEN 1 ELSE 0 END) AS facebook
                FROM posts
                """
            ).fetchone()

            recent_posts = connection.execute(
                """
                SELECT id, file_name, status, scheduled_time, created_at
                FROM posts
                ORDER BY created_at DESC
                LIMIT 10
                """
            ).fetchall()

        platform_summary = get_platform_summary()
        published_counts = platform_summary.get("published_counts", {})

        platform_breakdown = {}
        for platform in ("linkedin", "twitter", "instagram", "facebook"):
            platform_breakdown[platform] = {
                "published": published_counts.get(platform, 0),
                "total_content": content_counts[platform] if content_counts else 0,
            }

        return {
            "total_posts": post_counts["total_posts"] or 0,
            "published_posts": post_counts["published_posts"] or 0,
            "pending_posts": post_counts["pending_posts"] or 0,
            "approved_posts": post_counts["approved_posts"] or 0,
            "rejected_posts": post_counts["rejected_posts"] or 0,
            "scheduled_posts": post_counts["scheduled_posts"] or 0,
            "platform_breakdown": platform_breakdown,
            "recent_posts": [dict(row) for row in recent_posts],
            "analytics_events": platform_summary.get("by_platform", {}),
        }
    except sqlite3.Error as exc:
        raise AnalyticsError(f"Failed to fetch analytics: {exc}") from exc
