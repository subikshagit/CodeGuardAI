
import json
import sqlite3
from pathlib import Path

from app.config import settings


def db():
    path = Path(settings.database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row

    return conn


def init_db():
    with db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reviews (
                id TEXT PRIMARY KEY,
                filename TEXT,
                language TEXT,
                created_at TEXT,
                quality_score INTEGER,
                result_json TEXT
            )
            """
        )

        # Safely migrate existing databases.
        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(reviews)"
            ).fetchall()
        }

        if "user_id" not in columns:
            conn.execute(
                "ALTER TABLE reviews ADD COLUMN user_id INTEGER"
            )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_reviews_user_id
            ON reviews(user_id)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_reviews_created_at
            ON reviews(created_at)
            """
        )


def save(result: dict, user_id: int):
    with db() as conn:
        conn.execute(
            """
            INSERT INTO reviews (
                id,
                filename,
                language,
                created_at,
                quality_score,
                result_json,
                user_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result["id"],
                result["filename"],
                result["language"],
                result["created_at"],
                result["quality_score"],
                json.dumps(result),
                user_id,
            ),
        )


def history(user_id: int):
    """Return only reviews belonging to the specified user."""

    with db() as conn:
        rows = conn.execute(
            """
            SELECT
                id,
                filename,
                language,
                created_at,
                quality_score
            FROM reviews
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT 40
            """,
            (user_id,),
        ).fetchall()

        return [dict(row) for row in rows]


def get_review(review_id: str, user_id: int):
    """Retrieve a review only if it belongs to the specified user."""

    with db() as conn:
        row = conn.execute(
            """
            SELECT result_json
            FROM reviews
            WHERE id = ? AND user_id = ?
            """,
            (review_id, user_id),
        ).fetchone()

        return json.loads(row["result_json"]) if row else None


def admin_history():
    """Return platform-wide review history for administrators."""

    with db() as conn:
        rows = conn.execute(
            """
            SELECT
                r.id,
                r.filename,
                r.language,
                r.created_at,
                r.quality_score,
                r.user_id,
                u.name AS user_name,
                u.email AS user_email
            FROM reviews r
            LEFT JOIN users u ON u.id = r.user_id
            ORDER BY r.created_at DESC
            """,
        ).fetchall()

        return [
            {
                **dict(row),
                "user_name": row["user_name"] or "Legacy / Unknown User",
                "user_email": row["user_email"] or None,
            }
            for row in rows
        ]


def get_review_for_admin(review_id: str):
    """Retrieve any review for administrator monitoring."""

    with db() as conn:
        row = conn.execute(
            """
            SELECT result_json
            FROM reviews
            WHERE id = ?
            """,
            (review_id,),
        ).fetchone()

        return json.loads(row["result_json"]) if row else None


def user_analytics(user_id: int):
    """Return review statistics for an individual user."""

    with db() as conn:
        stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_reviews,
                COALESCE(AVG(quality_score), 0) AS average_quality
            FROM reviews
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

        return {
            "total_reviews": stats["total_reviews"],
            "average_quality": round(stats["average_quality"], 2),
        }


def admin_analytics():
    """Return platform-wide review statistics."""

    with db() as conn:
        stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_reviews,
                COALESCE(AVG(quality_score), 0) AS average_quality,
                COUNT(
                    CASE
                        WHEN created_at >= datetime('now', '-7 days')
                        THEN 1
                    END
                ) AS reviews_last_7_days
            FROM reviews
            """
        ).fetchone()

        languages = conn.execute(
            """
            SELECT language, COUNT(*) AS count
            FROM reviews
            GROUP BY language
            ORDER BY count DESC
            """
        ).fetchall()

        return {
            "total_reviews": stats["total_reviews"],
            "average_quality": round(stats["average_quality"], 2),
            "reviews_last_7_days": stats["reviews_last_7_days"],
            "language_usage": {
                row["language"]: row["count"]
                for row in languages
            },
        }
