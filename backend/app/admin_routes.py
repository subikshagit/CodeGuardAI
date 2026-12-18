import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.dependencies import require_admin
from app import storage
from app.storage import db
from app.user_store import (
    get_user_by_id,
    list_users,
)

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"],
)


class UserStatusUpdate(BaseModel):
    is_active: bool


def get_review_analytics(result_json):
    """Extract analytics from a stored review result."""

    try:
        result = json.loads(result_json)
    except (TypeError, json.JSONDecodeError):
        result = {}

    findings = result.get("findings", [])
    metrics = result.get("metrics", {})

    severity_counts = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0,
        "info": 0,
    }

    for finding in findings:
        severity = finding.get("severity")
        if severity in severity_counts:
            severity_counts[severity] += 1

    return {
        "summary": result.get("summary"),
        "ai_summary": result.get("ai_summary"),
        "analysis_mode": metrics.get("analysis_mode", "unknown"),
        "total_findings": len(findings),
        "severity_counts": severity_counts,
    }


@router.get("/stats")
def get_admin_stats(
    current_user: dict = Depends(require_admin),
):
    users = list_users()

    total_users = len(users)
    active_users = sum(
        1 for user in users if user["is_active"]
    )
    inactive_users = total_users - active_users

    admin_users = sum(
        1 for user in users if user["role"] == "admin"
    )

    review_stats = storage.admin_analytics()
    recent_reviews = storage.admin_history()[:5]

    return {
        "total_users": total_users,
        "active_users": active_users,
        "inactive_users": inactive_users,
        "admin_users": admin_users,
        "total_reviews": review_stats["total_reviews"],
        "average_quality": review_stats["average_quality"],
        "reviews_last_7_days": review_stats["reviews_last_7_days"],
        "language_usage": review_stats["language_usage"],
        "recent_reviews": recent_reviews,
    }

@router.get("/users")
def get_admin_users(
    current_user: dict = Depends(require_admin),
):
    """Return all users without exposing password hashes."""

    return {
        "users": list_users()
    }


@router.patch("/users/{user_id}/status")
def change_user_status(
    user_id: int,
    request: UserStatusUpdate,
    current_user: dict = Depends(require_admin),
):
    """Activate or deactivate a user account safely."""

    target_user = get_user_by_id(user_id)

    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    if (
        user_id == current_user["id"]
        and not request.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )

    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")

        target = connection.execute(
            """
            SELECT id, name, email, role, is_active
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

        if not target:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )

        if not request.is_active and target["role"] == "admin":
            active_admins = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM users
                WHERE role = 'admin' AND is_active = 1
                """
            ).fetchone()["total"]

            if target["is_active"] and active_admins <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot deactivate the last active administrator.",
                )

        connection.execute(
            """
            UPDATE users
            SET is_active = ?
            WHERE id = ?
            """,
            (int(request.is_active), user_id),
        )

        updated_user = connection.execute(
            """
            SELECT id, name, email, role, is_active, created_at
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

    return {
        "message": (
            "User activated successfully."
            if request.is_active
            else "User deactivated successfully."
        ),
        "user": dict(updated_user),
    }


@router.get("/reviews")
def get_all_reviews(
    language: str | None = Query(default=None),
    user_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(require_admin),
):
    """Monitor review activity across all users."""

    conditions = []
    parameters = []

    if language:
        conditions.append("r.language = ?")
        parameters.append(language)

    if user_id is not None:
        conditions.append("r.user_id = ?")
        parameters.append(user_id)

    where_clause = (
        "WHERE " + " AND ".join(conditions)
        if conditions
        else ""
    )

    with db() as connection:
        total = connection.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM reviews r
            {where_clause}
            """,
            parameters,
        ).fetchone()["total"]

        rows = connection.execute(
            f"""
            SELECT
                r.id,
                r.filename,
                r.language,
                r.created_at,
                r.quality_score,
                r.user_id,
                u.name AS user_name,
                u.email AS user_email,
                r.result_json
            FROM reviews r
            LEFT JOIN users u ON u.id = r.user_id
            {where_clause}
            ORDER BY r.created_at DESC
            LIMIT ? OFFSET ?
            """,
            parameters + [limit, offset],
        ).fetchall()

    reviews = []

    for row in rows:
        review = dict(row)
        analytics = get_review_analytics(
            review.pop("result_json")
        )
        review.update(analytics)
        review["user_name"] = (
            review["user_name"] or "Legacy / Unknown User"
        )
        reviews.append(review)

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "reviews": reviews,
    }


@router.get("/reviews/{review_id}")
def get_admin_review(
    review_id: str,
    current_user: dict = Depends(require_admin),
):
    """Retrieve a review result for administrator inspection."""

    with db() as connection:
        row = connection.execute(
            """
            SELECT
                r.*,
                u.name AS user_name,
                u.email AS user_email
            FROM reviews r
            LEFT JOIN users u ON u.id = r.user_id
            WHERE r.id = ?
            """,
            (review_id,),
        ).fetchone()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found.",
        )

    review = dict(row)
    result = json.loads(review.pop("result_json"))

    result["user_id"] = review["user_id"]
    result["user_name"] = (
        review["user_name"] or "Legacy / Unknown User"
    )
    result["user_email"] = review["user_email"]

    return result


@router.get("/users/{user_id}/analytics")
def get_user_analytics(
    user_id: int,
    current_user: dict = Depends(require_admin),
):
    """Return review analytics for an individual user."""

    user = get_user_by_id(user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    with db() as connection:
        rows = connection.execute(
            """
            SELECT
                id,
                filename,
                language,
                created_at,
                quality_score,
                result_json
            FROM reviews
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user_id,),
        ).fetchall()

    total_reviews = len(rows)
    scores = [
        row["quality_score"]
        for row in rows
        if row["quality_score"] is not None
    ]

    language_breakdown = {}
    severity_totals = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0,
        "info": 0,
    }

    review_history = []

    for row in rows:
        language = row["language"]
        language_breakdown[language] = (
            language_breakdown.get(language, 0) + 1
        )

        analytics = get_review_analytics(
            row["result_json"]
        )

        for severity, count in analytics["severity_counts"].items():
            severity_totals[severity] += count

        review_history.append({
            "id": row["id"],
            "filename": row["filename"],
            "language": language,
            "created_at": row["created_at"],
            "quality_score": row["quality_score"],
            "total_findings": analytics["total_findings"],
            "analysis_mode": analytics["analysis_mode"],
        })

    return {
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"],
            "is_active": user["is_active"],
            "created_at": user["created_at"],
        },
        "total_reviews": total_reviews,
        "average_quality": round(sum(scores) / len(scores), 2) if scores else 0,
        "reviews": review_history,
        "analytics": {
            "total_reviews": total_reviews,
            "average_quality_score": round(
                sum(scores) / len(scores), 2
            ) if scores else 0,
            "language_breakdown": language_breakdown,
            "severity_totals": severity_totals,
        },
        "review_history": review_history,
    }
