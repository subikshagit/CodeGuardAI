
from typing import Any

from app.storage import db


def init_user_db():
    """Create the users table if it does not exist."""

    with db() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user'
                    CHECK(role IN ('user', 'admin')),
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def create_user(
    name: str,
    email: str,
    password_hash: str,
    role: str = "user",
) -> int:
    """Create a user and return the new user ID."""

    if role not in {"user", "admin"}:
        raise ValueError("Invalid user role.")

    with db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO users (
                name,
                email,
                password_hash,
                role
            )
            VALUES (?, ?, ?, ?)
            """,
            (name.strip(), email.strip().lower(), password_hash, role),
        )

        return int(cursor.lastrowid)


def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Find a user by email address."""

    with db() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM users
            WHERE email = ?
            """,
            (email.strip().lower(),),
        ).fetchone()

        return dict(row) if row else None


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    """Find a user by ID."""

    with db() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

        return dict(row) if row else None


def list_users() -> list[dict[str, Any]]:
    """Return users without exposing password hashes."""

    with db() as connection:
        rows = connection.execute(
            """
            SELECT id, name, email, role, is_active, created_at
            FROM users
            ORDER BY created_at DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]


def count_admins() -> int:
    """Return the number of administrator accounts."""

    with db() as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM users
            WHERE role = 'admin'
            """
        ).fetchone()

        return int(row["total"])


def update_user_status(
    user_id: int,
    is_active: bool,
) -> bool:
    """Activate or deactivate a user."""

    with db() as connection:
        cursor = connection.execute(
            """
            UPDATE users
            SET is_active = ?
            WHERE id = ?
            """,
            (int(is_active), user_id),
        )

        return cursor.rowcount > 0
