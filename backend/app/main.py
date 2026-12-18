
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.schemas import ComplexityAnalysis, ComplexityRequest, ReviewRequest, ReviewResult
from app.analyzers import analyze
from app.complexity import analyze_complexity
from app.code_generation import router as code_generation_router
from app.llm import review as llm_review
from app import storage
from app.user_store import init_user_db
from app.auth_routes import router as auth_router
from app.admin_routes import router as admin_router
from app.dependencies import get_current_user
from app.system_settings import read_settings, router as settings_router


app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(settings_router)
app.include_router(code_generation_router)


@app.on_event("startup")
def startup():
    storage.init_db()
    init_user_db()


@app.get("/")
def root():
    return {
        "status": "ok",
        "service": settings.app_name,
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": settings.app_name,
    }


@app.post("/api/complexity", response_model=ComplexityAnalysis)
def analyze_code_complexity(
    req: ComplexityRequest,
    current_user: dict = Depends(get_current_user),
):
    config = read_settings()
    if len(req.code) > config.max_code_chars:
        raise HTTPException(
            status_code=413,
            detail=f"Submitted code exceeds the {config.max_code_chars:,} character limit.",
        )
    return analyze_complexity(req.code, req.language)


@app.post("/api/reviews", response_model=ReviewResult)
async def create_review(
    req: ReviewRequest,
    current_user: dict = Depends(get_current_user),
):
    config = read_settings()
    if len(req.code) > config.max_code_chars:
        raise HTTPException(
            status_code=413,
            detail=f"Submitted code exceeds the {config.max_code_chars:,} character limit.",
        )

    findings = analyze(req.code, req.language)

    ai_summary = None
    ai_findings = []

    if req.include_ai and config.ai_enabled:
        try:
            ai_summary, ai_findings = await llm_review(
                code=req.code,
                language=req.language,
                filename=req.filename,
                existing=findings,
                provider=config.ai_provider,
                runtime_config=config,
            )

            if not isinstance(ai_findings, list):
                ai_findings = []

            findings.extend(ai_findings)

        except Exception as exc:
            ai_summary = (
                f"AI review unavailable: "
                f"{type(exc).__name__}: {exc}"
            )
            ai_findings = []

    else:
        ai_summary = "AI review was disabled for this analysis."

    weights = {
        "critical": 20,
        "high": 12,
        "medium": 6,
        "low": 2,
        "info": 0,
    }

    score = max(
        0,
        100 - sum(
            weights.get(f.severity, 0)
            for f in findings
        ),
    )

    counts = {
        severity: sum(
            1
            for finding in findings
            if finding.severity == severity
        )
        for severity in weights
    }

    ai_success = (
        req.include_ai
        and ai_summary is not None
        and not ai_summary.startswith("AI review unavailable")
        and not ai_summary.startswith("AI review was disabled")
        and not ai_summary.startswith("AI review failed")
    )

    analysis_mode = (
        "static + AI"
        if ai_success
        else "static"
    )

    result = ReviewResult(
        id=str(uuid4()),
        filename=req.filename,
        language=req.language,
        created_at=datetime.now(timezone.utc).isoformat(),
        quality_score=score,
        summary=f"Review completed with {len(findings)} finding(s).",
        findings=findings,
        metrics={
            "lines_of_code": sum(
                bool(line.strip())
                for line in req.code.splitlines()
            ),
            "total_findings": len(findings),
            "severity_counts": counts,
            "analysis_mode": analysis_mode,
        },
        ai_summary=ai_summary,
        complexity_analysis=analyze_complexity(req.code, req.language),
    )

    # Save the review against the authenticated user.
    storage.save(
        result.model_dump(),
        user_id=current_user["id"],
    )

    return result


@app.get("/api/reviews")
def list_reviews(
    current_user: dict = Depends(get_current_user),
):
    # Users can see only their own review history.
    return storage.history(
        user_id=current_user["id"],
    )


@app.get("/api/reviews/{review_id}")
def get_review(
    review_id: str,
    current_user: dict = Depends(get_current_user),
):
    # Prevent users from accessing another user's review.
    item = storage.get_review(
        review_id=review_id,
        user_id=current_user["id"],
    )

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Review not found.",
        )

    return item
