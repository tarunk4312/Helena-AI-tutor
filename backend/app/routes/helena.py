"""Helena Intelligence API — centralized brain endpoints."""

from __future__ import annotations

import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.auth_middleware import get_current_user
from app.models.user import User
from app.models.student_intelligence import LearningRecommendation, PDFDocument, StudentProfile
from app.services.helena_engine import (
    sync_student_intelligence,
    get_student_summary_for_dashboard,
    build_rich_student_context,
    get_helena_motivation_message,
    get_or_create_profile,
    get_adaptive_difficulty,
    record_study_session,
    _load_json,
)
from app.utils.time import utc_now

logger = logging.getLogger("ai-tutor")
router = APIRouter(prefix="/api/helena", tags=["Helena Intelligence"])


# ─── Student Intelligence ────────────────────────────────────────────────────

@router.get("/profile")
def get_student_intelligence(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the full student intelligence profile."""
    try:
        sync_student_intelligence(db, current_user.id)
    except Exception as e:
        logger.warning("Sync failed: %s", e)
    return get_student_summary_for_dashboard(db, current_user.id)


@router.get("/context")
def get_student_context(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the rich student context Helena uses for personalized responses."""
    return build_rich_student_context(db, current_user.id)


@router.post("/sync")
def trigger_sync(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Manually trigger a full intelligence sync."""
    profile = sync_student_intelligence(db, current_user.id)
    return {
        "synced": True,
        "weak_topics": _load_json(profile.weak_topics, []),
        "strong_topics": _load_json(profile.strong_topics, []),
        "study_streak": profile.study_streak_days,
        "engagement_score": profile.engagement_score,
    }


@router.get("/motivation")
def get_motivation(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get Helena's personalized motivational message for the student."""
    profile = get_or_create_profile(db, current_user.id)
    return {
        "message": get_helena_motivation_message(profile),
        "motivation_level": profile.motivation_level,
        "study_streak": profile.study_streak_days,
        "engagement_score": profile.engagement_score,
    }


# ─── Recommendations ─────────────────────────────────────────────────────────

@router.get("/recommendations")
def get_recommendations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get Helena's current learning recommendations."""
    recs = (
        db.query(LearningRecommendation)
        .filter(
            LearningRecommendation.user_id == current_user.id,
            LearningRecommendation.is_completed.is_(False),
            LearningRecommendation.is_dismissed.is_(False),
        )
        .order_by(LearningRecommendation.priority.desc())
        .limit(8)
        .all()
    )
    return [
        {
            "id": r.id,
            "type": r.recommendation_type,
            "title": r.title,
            "description": r.description,
            "subject": r.subject,
            "topic": r.topic,
            "priority": r.priority,
            "action_data": _load_json(r.action_data, {}),
        }
        for r in recs
    ]


class RecommendationAction(BaseModel):
    action: str  # "complete" or "dismiss"


@router.patch("/recommendations/{rec_id}")
def update_recommendation(
    rec_id: int,
    payload: RecommendationAction,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec = db.query(LearningRecommendation).filter(
        LearningRecommendation.id == rec_id,
        LearningRecommendation.user_id == current_user.id,
    ).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    if payload.action == "complete":
        rec.is_completed = True
    elif payload.action == "dismiss":
        rec.is_dismissed = True
    db.commit()
    return {"id": rec_id, "action": payload.action}


# ─── Achievements ─────────────────────────────────────────────────────────────

@router.get("/achievements")
def get_achievements(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all student achievements."""
    from app.models.student_intelligence import Achievement
    profile = get_or_create_profile(db, current_user.id)
    achievements = (
        db.query(Achievement)
        .filter(Achievement.profile_id == profile.id)
        .order_by(Achievement.earned_at.desc())
        .all()
    )
    return [
        {
            "id": a.badge_id,
            "name": a.badge_name,
            "description": a.badge_description,
            "icon": a.badge_icon,
            "color": a.badge_color,
            "earned_at": str(a.earned_at),
            "context": a.context,
        }
        for a in achievements
    ]


# ─── Adaptive Quiz Difficulty ─────────────────────────────────────────────────

@router.get("/adaptive-difficulty")
def get_adaptive_difficulty_endpoint(
    topic: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get Helena's recommended quiz difficulty for a topic."""
    difficulty = get_adaptive_difficulty(db, current_user.id, topic)
    return {"topic": topic, "recommended_difficulty": difficulty}


# ─── PDF Analysis ─────────────────────────────────────────────────────────────

@router.post("/analyze-pdf")
async def analyze_pdf(
    file: UploadFile = File(...),
    subject: str = Form(""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Helena analyzes a PDF and extracts topics, summary, and recommendations."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    try:
        from app.utils.pdf_utils import read_pdf_text
        from app.services.ai_service import get_ai_response
        from app.services.chat_prompts import PDF_ANALYSIS_SYSTEM_PROMPT

        contents = await file.read()
        text_content = read_pdf_text(contents)

        if not text_content.strip():
            raise HTTPException(status_code=400, detail="Could not extract text from PDF")

        # Helena analyzes the PDF
        analysis_prompt = f"Analyze this document content:\n\n{text_content[:6000]}"
        raw = get_ai_response(
            [{"role": "user", "content": analysis_prompt}],
            mode="analysis",
        )

        # Parse JSON response
        analysis = {}
        try:
            content = (raw or "").strip()
            if "```json" in content:
                content = content.split("```json", 1)[1].split("```", 1)[0]
            elif "```" in content:
                content = content.split("```", 1)[1].split("```", 1)[0]
            analysis = json.loads(content) if content else {}
        except Exception:
            analysis = {
                "summary": "Document analyzed successfully.",
                "main_topics": [],
                "difficulty_level": "intermediate",
                "key_concepts": [],
                "suggested_quiz_topics": [],
                "study_recommendations": [],
                "estimated_study_hours": 2,
            }

        # Save PDF document record
        pdf_doc = PDFDocument(
            user_id=current_user.id,
            filename=file.filename,
            subject=subject or analysis.get("difficulty_level", ""),
            extracted_topics=json.dumps(analysis.get("main_topics", [])),
            summary=analysis.get("summary", ""),
            helena_analysis=json.dumps(analysis),
            difficulty_level=analysis.get("difficulty_level", "intermediate"),
            analyzed_at=utc_now(),
        )
        db.add(pdf_doc)
        db.commit()
        db.refresh(pdf_doc)

        return {
            "pdf_id": pdf_doc.id,
            "filename": file.filename,
            "analysis": analysis,
            "text_preview": text_content[:500],
            "char_count": len(text_content),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF analysis failed: {str(e)}")


# ─── Study Session Tracking ───────────────────────────────────────────────────

class SessionRequest(BaseModel):
    session_type: str = Field(..., max_length=30)
    subject: Optional[str] = Field(None, max_length=100)
    topic: Optional[str] = Field(None, max_length=200)
    duration_minutes: int = Field(0, ge=0)


@router.post("/session")
def log_study_session(
    payload: SessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Log a study session for analytics."""
    record_study_session(
        db,
        user_id=current_user.id,
        session_type=payload.session_type,
        subject=payload.subject,
        topic=payload.topic,
        duration_minutes=payload.duration_minutes,
    )
    db.commit()
    return {"logged": True}


# ─── Helena's Personalized Insights ──────────────────────────────────────────

@router.get("/insights")
def get_helena_insights(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get Helena's real-time personalized insights for the student."""
    try:
        sync_student_intelligence(db, current_user.id)
    except Exception as e:
        logger.warning("Sync failed: %s", e)

    profile = get_or_create_profile(db, current_user.id)
    context = build_rich_student_context(db, current_user.id)

    weak = _load_json(profile.weak_topics, [])
    strong = _load_json(profile.strong_topics, [])
    mastered = _load_json(profile.mastered_topics, [])

    # Build insight cards
    insights = []

    if weak:
        insights.append({
            "type": "warning",
            "icon": "fa-exclamation-triangle",
            "color": "#f59e0b",
            "title": "Topics Needing Attention",
            "message": f"Helena has detected that you need more practice in: {', '.join(weak[:3])}",
            "action": {"label": "Practice Now", "type": "quiz", "topic": weak[0]},
        })

    if mastered:
        insights.append({
            "type": "success",
            "icon": "fa-trophy",
            "color": "#10b981",
            "title": "Topics You've Mastered",
            "message": f"Excellent work! You've mastered: {', '.join(mastered[:3])}",
            "action": None,
        })

    if profile.study_streak_days >= 3:
        insights.append({
            "type": "info",
            "icon": "fa-fire",
            "color": "#ef4444",
            "title": f"{profile.study_streak_days}-Day Study Streak!",
            "message": "You're on a roll! Keep studying daily to maintain your momentum.",
            "action": None,
        })

    if profile.motivation_level == "low":
        insights.append({
            "type": "motivation",
            "icon": "fa-heart",
            "color": "#a855f7",
            "title": "Helena Misses You",
            "message": "It's been a while since you studied. Even 15 minutes today will make a difference!",
            "action": {"label": "Start Learning", "type": "chat"},
        })

    return {
        "insights": insights,
        "motivation_message": get_helena_motivation_message(profile),
        "quick_stats": {
            "streak": profile.study_streak_days,
            "engagement": profile.engagement_score,
            "weak_count": len(weak),
            "mastered_count": len(mastered),
            "strong_count": len(strong),
        },
    }
