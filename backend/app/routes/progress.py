import asyncio
import logging
import re
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.middleware.auth_middleware import get_current_user
from app.models.user import User
from app.models.conversation import Conversation, Message
from app.models.quiz import QuizAttempt
from app.models.roadmap import Roadmap, RoadmapTopic
from app.services.ai_service import generate_roadmap_with_ai
from app.utils.pdf_utils import read_pdf_text
from app.utils.performance import build_quiz_performance_data, score_trend
from app.utils.time import utc_now

logger = logging.getLogger("ai-tutor")
router = APIRouter(prefix="/api/progress", tags=["Progress"])


class RoadmapRequest(BaseModel):
    subject: str = Field(..., min_length=1, max_length=100)
    class_grade: str = Field(..., min_length=1, max_length=100)
    topics: str = Field(..., min_length=1, max_length=4000)
    exam_date: Optional[str] = Field(None, max_length=50)
    completion_time: Optional[str] = Field(None, max_length=100)
    current_level: Optional[str] = Field("Intermediate", max_length=50)
    daily_hours: Optional[int] = Field(2, ge=1, le=12)
    learning_goals: Optional[str] = Field(None, max_length=500)


def extract_topics_from_pdf_text(text: str) -> List[str]:
    if not text:
        return []

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    topics = []
    for line in lines:
        if len(topics) >= 10:
            break
        if re.match(r'^(Topic|Chapter|Section|Unit|Lesson)\b', line, re.IGNORECASE):
            cleaned = re.sub(r'^(Topic|Chapter|Section|Unit|Lesson)\s*[:\-]?\s*', '', line, flags=re.IGNORECASE).strip()
            if cleaned and cleaned not in topics:
                topics.append(cleaned)
        elif len(line) < 60 and not line.endswith(':') and not line.endswith('.') and re.search(r'[A-Za-z]', line):
            if line not in topics:
                topics.append(line)

    if topics:
        return topics

    bullet_splits = re.split(r'\n[\-\u2022\*]\s*', text)
    for item in bullet_splits:
        candidate = item.strip()
        if 4 <= len(candidate) <= 80 and candidate not in topics:
            topics.append(candidate)
            if len(topics) >= 10:
                break

    if topics:
        return topics

    return ["Complete syllabus from PDF"]


@router.get("/dashboard")
def get_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Unified dashboard: quiz, chat, roadmap, and AI learning analytics."""
    try:
        from app.services.dashboard_analytics_service import build_dashboard_payload

        payload = build_dashboard_payload(db, current_user.id)
        analytics = payload.get("analytics", {})

        quiz_attempts = db.query(QuizAttempt).filter(
            QuizAttempt.user_id == current_user.id,
            QuizAttempt.completed == True,
        ).all()
        total_correct = sum(a.correct_answers or 0 for a in quiz_attempts)
        total_questions = sum(a.total_questions or 0 for a in quiz_attempts)

        helena_summary = {}
        try:
            from app.services.helena_engine import get_student_summary_for_dashboard
            helena_summary = get_student_summary_for_dashboard(db, current_user.id)
        except Exception as e:
            logger.warning("Helena summary failed: %s", e)

        return {
            "user": {
                "username": current_user.username,
                "full_name": current_user.full_name,
                "grade_class": current_user.grade_class,
                "favorite_subject": current_user.favorite_subject,
                "member_since": str(current_user.created_at),
            },
            "stats": {
                "total_conversations": analytics.get("total_conversations", 0),
                "total_messages": analytics.get("total_chat_messages", 0),
                "total_quizzes": analytics.get("total_quizzes", 0),
                "average_score": analytics.get("average_score", 0),
                "accuracy_rate": analytics.get("accuracy_rate", 0),
                "learning_progress_pct": analytics.get("learning_progress_pct", 0),
                "topics_completed": analytics.get("topics_completed", 0),
                "subjects_studied": len(analytics.get("subjects_studied", [])),
                "total_correct_answers": total_correct,
                "total_questions_attempted": total_questions,
            },
            "subjects": payload.get("subjects", []),
            "recent_quizzes": payload.get("recent_quizzes", []),
            "analytics": analytics,
            "helena": helena_summary,
        }
    except Exception as exc:
        logger.exception("Dashboard build failed: %s", exc)
        raise HTTPException(
            status_code=500,
            detail="Could not load dashboard analytics. Please try again.",
        ) from exc


@router.post("/dashboard/sync")
def sync_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Force refresh of dashboard analytics (called after quiz/chat)."""
    from app.services.dashboard_analytics_service import sync_learning_progress

    progress = sync_learning_progress(db, current_user.id)
    return {
        "message": "Dashboard analytics updated",
        "last_synced_at": str(progress.last_synced_at),
        "learning_progress_pct": progress.learning_progress_pct,
    }


@router.post("/roadmap/pdf")
async def create_roadmap_from_pdf(
    file: UploadFile = File(...),
    subject: str = Form(...),
    class_grade: str = Form(...),
    topics: str = Form(""),
    exam_date: str = Form(None),
    completion_time: str = Form(None),
    current_level: str = Form("Intermediate"),
    daily_hours: int = Form(2),
    learning_goals: str = Form(""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create personalized roadmap from PDF (fast topic extract + single AI call)."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    logger.info(
        "POST /roadmap/pdf user=%s subject=%s file=%s",
        current_user.id,
        subject,
        file.filename,
    )

    try:
        contents = await file.read()
        logger.info("PDF read: %s bytes", len(contents))

        text_content = await asyncio.to_thread(read_pdf_text, contents)
        if not text_content.strip() or len(text_content.strip()) < 50:
            raise HTTPException(
                status_code=400,
                detail="Could not extract sufficient text from PDF. Use a text-based PDF or enter topics manually.",
            )

        from app.services.roadmap_service import generate_and_save_roadmap, serialize_roadmap_response

        roadmap = await asyncio.to_thread(
            generate_and_save_roadmap,
            db,
            current_user,
            subject=subject.strip(),
            class_grade=class_grade.strip(),
            topics_text=topics,
            exam_date=exam_date,
            completion_time=completion_time,
            current_level=current_level,
            daily_hours=daily_hours,
            learning_goals=learning_goals,
            pdf_text=text_content,
            roadmap_type="syllabus_based",
        )

        try:
            from app.services.helena_engine import sync_student_intelligence
            sync_student_intelligence(db, current_user.id)
        except Exception as exc:
            logger.warning("Helena sync failed after roadmap: %s", exc)

        payload = serialize_roadmap_response(roadmap)
        payload["total_roadmaps"] = db.query(Roadmap).filter(
            Roadmap.user_id == current_user.id,
            Roadmap.is_archived == False,
        ).count()
        return payload
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        logger.exception("Roadmap PDF generation failed: %s", exc)
        raise HTTPException(
            status_code=500,
            detail=f"Roadmap generation failed: {exc}. A fallback may still be available on retry.",
        ) from exc


@router.post("/roadmap")
async def create_roadmap(
    request: RoadmapRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create roadmap without PDF — adds a new record; keeps all previous roadmaps."""
    logger.info(
        "POST /roadmap user=%s subject=%s topics_len=%s",
        current_user.id,
        request.subject,
        len(request.topics or ""),
    )

    if not request.topics or not request.topics.strip():
        raise HTTPException(status_code=400, detail="Please provide at least one topic.")

    try:
        from app.services.roadmap_service import generate_and_save_roadmap, serialize_roadmap_response

        roadmap = await asyncio.to_thread(
            generate_and_save_roadmap,
            db,
            current_user,
            subject=request.subject.strip(),
            class_grade=request.class_grade.strip(),
            topics_text=request.topics,
            exam_date=request.exam_date,
            completion_time=request.completion_time,
            current_level=request.current_level,
            daily_hours=request.daily_hours,
            learning_goals=request.learning_goals or "",
            pdf_text=None,
            roadmap_type="manual",
        )

        try:
            from app.services.helena_engine import sync_student_intelligence
            sync_student_intelligence(db, current_user.id)
        except Exception as exc:
            logger.warning("Helena sync failed after roadmap: %s", exc)

        payload = serialize_roadmap_response(roadmap)
        payload["total_roadmaps"] = db.query(Roadmap).filter(
            Roadmap.user_id == current_user.id,
            Roadmap.is_archived == False,
        ).count()
        return payload
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        logger.exception("Roadmap generation failed: %s", exc)
        raise HTTPException(
            status_code=500,
            detail=f"Roadmap generation failed: {exc}",
        ) from exc


@router.get("/roadmap")
def get_current_roadmap(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get most recent active roadmap"""
    roadmap = db.query(Roadmap).filter(
        Roadmap.user_id == current_user.id,
        Roadmap.is_active == True
    ).order_by(Roadmap.created_at.desc()).first()

    if not roadmap:
        return {"roadmap": None}

    # Update last accessed
    roadmap.last_accessed_at = utc_now()
    db.commit()

    return {
        "id": roadmap.id,
        "subject": roadmap.subject,
        "title": roadmap.title,
        "class_grade": roadmap.class_grade,
        "exam_date": roadmap.exam_date,
        "completion_time": roadmap.completion_time,
        "current_level": roadmap.current_level,
        "estimated_hours": roadmap.estimated_hours,
        "hours_spent": roadmap.hours_spent,
        "total_topics": roadmap.total_topics,
        "completed_topics": roadmap.completed_topics,
        "progress_percentage": roadmap.progress_percentage,
        "roadmap": roadmap.markdown_content,
        "topics": [
            {
                "id": t.id,
                "name": t.topic_name,
                "week": t.week_number,
                "day": t.day_number,
                "difficulty": t.difficulty_level,
                "estimated_hours": t.estimated_hours,
                "completed": t.is_completed,
                "progress": t.progress_percentage,
                "quiz_score": t.quiz_score,
                "quiz_attempts": t.quiz_attempts
            }
            for t in roadmap.topics.order_by(RoadmapTopic.order_num)
        ],
        "created_at": str(roadmap.created_at),
        "last_accessed": str(roadmap.last_accessed_at)
    }


@router.get("/roadmaps")
def get_all_roadmaps(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all roadmaps for current user (full history, never deleted on new create)."""
    from app.services.roadmap_service import list_roadmaps_summary

    return {"roadmaps": list_roadmaps_summary(db, current_user.id)}


@router.get("/roadmap/{roadmap_id}")
def get_roadmap_by_id(
    roadmap_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get specific roadmap by ID"""
    roadmap = db.query(Roadmap).filter(
        Roadmap.id == roadmap_id,
        Roadmap.user_id == current_user.id
    ).first()

    if not roadmap:
        raise HTTPException(status_code=404, detail="Roadmap not found")

    # Update last accessed
    roadmap.last_accessed_at = utc_now()
    db.commit()

    return {
        "id": roadmap.id,
        "subject": roadmap.subject,
        "title": roadmap.title,
        "class_grade": roadmap.class_grade,
        "exam_date": roadmap.exam_date,
        "completion_time": roadmap.completion_time,
        "current_level": roadmap.current_level,
        "estimated_hours": roadmap.estimated_hours,
        "hours_spent": roadmap.hours_spent,
        "total_topics": roadmap.total_topics,
        "completed_topics": roadmap.completed_topics,
        "progress_percentage": roadmap.progress_percentage,
        "roadmap": roadmap.markdown_content,
        "topics": [
            {
                "id": t.id,
                "name": t.topic_name,
                "week": t.week_number,
                "day": t.day_number,
                "difficulty": t.difficulty_level,
                "estimated_hours": t.estimated_hours,
                "completed": t.is_completed,
                "progress": t.progress_percentage,
                "quiz_score": t.quiz_score,
                "quiz_attempts": t.quiz_attempts
            }
            for t in roadmap.topics.order_by(RoadmapTopic.order_num)
        ],
        "created_at": str(roadmap.created_at)
    }


@router.delete("/roadmap/{roadmap_id}")
def delete_roadmap(
    roadmap_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete one roadmap owned by the current user, preserving all others."""
    roadmap = db.query(Roadmap).filter(
        Roadmap.id == roadmap_id,
        Roadmap.user_id == current_user.id
    ).first()

    if not roadmap:
        raise HTTPException(status_code=404, detail="Roadmap not found")

    try:
        db.delete(roadmap)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("Roadmap deletion failed user=%s roadmap=%s: %s", current_user.id, roadmap_id, exc)
        raise HTTPException(
            status_code=500,
            detail="Could not delete roadmap. Please try again.",
        ) from exc

    try:
        from app.services.cache_service import clear_cache_pattern, invalidate_roadmap
        invalidate_roadmap(current_user.id, roadmap_id)
        clear_cache_pattern(f"roadmap_list:{current_user.id}")
    except Exception as exc:
        logger.warning("Roadmap cache invalidation failed after deletion: %s", exc)

    try:
        from app.services.helena_engine import sync_student_intelligence
        sync_student_intelligence(db, current_user.id)
    except Exception as exc:
        logger.warning("Helena sync failed after roadmap deletion: %s", exc)

    return {"message": "Roadmap deleted successfully", "id": roadmap_id}


class TopicUpdate(BaseModel):
    completed: bool
    progress: Optional[float] = None
    time_spent: Optional[int] = None  # minutes


@router.patch("/roadmap/topics/{topic_id}")
def update_topic_status(
    topic_id: int,
    request: TopicUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update topic completion status and progress"""
    topic = db.query(RoadmapTopic).join(Roadmap).filter(
        RoadmapTopic.id == topic_id,
        Roadmap.user_id == current_user.id
    ).first()

    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    # Update topic
    topic.is_completed = request.completed
    if request.completed and not topic.completed_at:
        topic.completed_at = utc_now()
        topic.progress_percentage = 100.0
    elif not request.completed:
        topic.completed_at = None
        
    if request.progress is not None:
        topic.progress_percentage = min(100.0, max(0.0, request.progress))
        
    if request.time_spent is not None:
        topic.time_spent_minutes += request.time_spent

    # Update roadmap progress
    roadmap = topic.roadmap
    completed_count = db.query(RoadmapTopic).filter(
        RoadmapTopic.roadmap_id == roadmap.id,
        RoadmapTopic.is_completed == True
    ).count()
    
    roadmap.completed_topics = completed_count
    if roadmap.total_topics > 0:
        roadmap.progress_percentage = (completed_count / roadmap.total_topics) * 100
    
    # Update hours spent
    total_minutes = db.query(func.sum(RoadmapTopic.time_spent_minutes)).filter(
        RoadmapTopic.roadmap_id == roadmap.id
    ).scalar() or 0
    roadmap.hours_spent = total_minutes // 60
    
    roadmap.updated_at = utc_now()
    
    db.commit()

    # Sync with Helena
    try:
        from app.services.helena_engine import sync_student_intelligence
        sync_student_intelligence(db, current_user.id)
    except Exception as e:
        logger.warning("Helena sync failed: %s", e)

    return {
        "id": topic.id,
        "completed": topic.is_completed,
        "progress": topic.progress_percentage,
        "roadmap_progress": roadmap.progress_percentage
    }


@router.post("/roadmap/{roadmap_id}/sync-quiz")
def sync_roadmap_with_quiz(
    roadmap_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Sync roadmap topics with quiz performance"""
    roadmap = db.query(Roadmap).filter(
        Roadmap.id == roadmap_id,
        Roadmap.user_id == current_user.id
    ).first()

    if not roadmap:
        raise HTTPException(status_code=404, detail="Roadmap not found")

    # Get quiz attempts for this subject
    quiz_attempts = db.query(QuizAttempt).join(
        QuizAttempt.quiz
    ).filter(
        QuizAttempt.user_id == current_user.id,
        QuizAttempt.completed == True
    ).all()

    # Match topics with quiz performance
    updated_topics = 0
    for topic in roadmap.topics:
        # Find quizzes related to this topic
        related_quizzes = [
            qa for qa in quiz_attempts
            if topic.topic_name.lower() in (qa.quiz.title or "").lower() or
               topic.topic_name.lower() in (qa.quiz.topic or "").lower()
        ]
        
        if related_quizzes:
            # Update topic with quiz data
            topic.quiz_attempts = len(related_quizzes)
            topic.quiz_score = sum(qa.score for qa in related_quizzes) / len(related_quizzes)
            
            # Auto-complete if score is high
            if topic.quiz_score >= 80 and not topic.is_completed:
                topic.is_completed = True
                topic.completed_at = utc_now()
                topic.progress_percentage = 100.0
                updated_topics += 1
    
    # Recalculate roadmap progress
    completed_count = db.query(RoadmapTopic).filter(
        RoadmapTopic.roadmap_id == roadmap.id,
        RoadmapTopic.is_completed == True
    ).count()
    
    roadmap.completed_topics = completed_count
    if roadmap.total_topics > 0:
        roadmap.progress_percentage = (completed_count / roadmap.total_topics) * 100
    
    db.commit()

    return {
        "updated_topics": updated_topics,
        "progress_percentage": roadmap.progress_percentage,
        "message": f"Synced {updated_topics} topics with quiz performance"
    }


@router.get("/ai-analysis")
def get_ai_performance_analysis(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Generate AI-powered performance analysis and insights"""
    from app.services.ai_service import get_ai_response
    from datetime import timedelta
    import json

    # Fetch comprehensive performance data
    quiz_attempts = db.query(QuizAttempt).filter(
        QuizAttempt.user_id == current_user.id,
        QuizAttempt.completed == True
    ).order_by(QuizAttempt.completed_at.desc()).all()

    conversations = db.query(Conversation).filter(
        Conversation.user_id == current_user.id
    ).order_by(Conversation.created_at.desc()).all()

    # Calculate performance metrics
    total_quizzes = len(quiz_attempts)
    if total_quizzes > 0:
        avg_score = sum(a.score for a in quiz_attempts) / total_quizzes
        total_correct = sum(a.correct_answers for a in quiz_attempts)
        total_questions = sum(a.total_questions for a in quiz_attempts)
        accuracy_rate = (total_correct / total_questions * 100) if total_questions > 0 else 0
    else:
        avg_score = 0
        accuracy_rate = 0

    # Subject performance breakdown
    subject_stats = {}
    for attempt in quiz_attempts:
        subj = attempt.quiz.subject if attempt.quiz else "General"
        if subj not in subject_stats:
            subject_stats[subj] = {"scores": [], "count": 0}
        subject_stats[subj]["scores"].append(attempt.score)
        subject_stats[subj]["count"] += 1

    subject_performance = []
    for subj, data in subject_stats.items():
        avg_subj_score = sum(data["scores"]) / len(data["scores"])
        subject_performance.append({
            "subject": subj,
            "average_score": round(avg_subj_score, 1),
            "quizzes_taken": data["count"],
            "trend": score_trend(data["scores"]),
        })

    # Recent activity (last 30 days)
    thirty_days_ago = utc_now() - timedelta(days=30)
    recent_quizzes = [a for a in quiz_attempts if a.completed_at and a.completed_at > thirty_days_ago]
    recent_conversations = [c for c in conversations if c.created_at and c.created_at > thirty_days_ago]

    # Learning patterns
    learning_patterns = {
        "total_conversations": len(conversations),
        "total_quizzes": total_quizzes,
        "recent_activity": len(recent_quizzes) + len(recent_conversations),
        "subjects_covered": len(subject_stats),
        "average_accuracy": round(accuracy_rate, 1)
    }

    analysis_prompt = f"""Analyze this student's learning data. Use their actual numbers and subject names.

Student: {current_user.full_name or current_user.username}
Grade: {current_user.grade_class or 'Not specified'}
Favorite subject: {current_user.favorite_subject or 'Not specified'}

Metrics: {total_quizzes} quizzes, {avg_score:.1f}% average, {accuracy_rate:.1f}% accuracy
Subject breakdown: {json.dumps(subject_performance)}
Last 30 days: {len(recent_quizzes)} quizzes, {len(recent_conversations)} chat sessions
Activity: {json.dumps(learning_patterns)}"""

    try:
        ai_response = get_ai_response(
            [{"role": "user", "content": analysis_prompt}],
            subject="",
            mode="analysis",
        )
        content = (ai_response or "").strip()
        if "```json" in content:
            content = content.split("```json", 1)[1].split("```", 1)[0]
        elif "```" in content:
            content = content.split("```", 1)[1].split("```", 1)[0]
        analysis_data = json.loads(content) if content else {}
        if analysis_data.get("focus_areas") and not analysis_data.get("strategies"):
            analysis_data["strategies"] = analysis_data["focus_areas"]
        elif analysis_data.get("strategies") and not analysis_data.get("focus_areas"):
            analysis_data["focus_areas"] = analysis_data["strategies"]
    except Exception:
        weak_subjects = [s["subject"] for s in subject_performance if s["average_score"] < 70]
        strong_subjects = [s["subject"] for s in subject_performance if s["average_score"] >= 80]
        analysis_data = {
            "assessment": (
                f"You completed {total_quizzes} quiz{'es' if total_quizzes != 1 else ''} "
                f"with a {avg_score:.1f}% average and {accuracy_rate:.1f}% accuracy."
                if total_quizzes > 0
                else "Start taking quizzes to see personalized performance insights here."
            ),
            "strengths": (
                [f"{s}: {next(x['average_score'] for x in subject_performance if x['subject'] == s)}% average" for s in strong_subjects]
                or (["No quiz data yet — complete a quiz to track strengths"] if total_quizzes == 0 else ["Steady performance across subjects"])
            ),
            "weaknesses": (
                [f"{s}: review core concepts and retake quizzes" for s in weak_subjects]
                or (["Take more quizzes to identify weak areas"] if total_quizzes == 0 else ["No major weak areas — keep practicing"])
            ),
            "trends": (
                f"{len(recent_quizzes)} quiz{'es' if len(recent_quizzes) != 1 else ''} and "
                f"{len(recent_conversations)} chat{'s' if len(recent_conversations) != 1 else ''} in the last 30 days."
            ),
            "recommendations": (
                [f"Take a practice quiz on {s}" for s in weak_subjects[:3]]
                or ["Generate a quiz on your current topic", "Ask Helena to explain topics you're learning"]
            ),
            "focus_areas": (
                [f"Review and practice: {s}" for s in weak_subjects[:3]]
                or [f"Continue building skills in {s}" for s in list(subject_stats.keys())[:3]]
                or ["Pick a subject and create a roadmap with your syllabus topics"]
            ),
            "predictions": (
                [f"With practice, {s} scores can improve" for s in weak_subjects[:2]]
                or ["Your performance trends will appear after more quiz attempts"]
            ),
        }
        # Backward compatibility for frontend using strategies key
        analysis_data["strategies"] = analysis_data.get("focus_areas", [])

    return {
        "performance_metrics": {
            "total_quizzes": total_quizzes,
            "average_score": round(avg_score, 1),
            "accuracy_rate": round(accuracy_rate, 1),
            "subjects_studied": len(subject_stats)
        },
        "subject_breakdown": subject_performance,
        "recent_activity": {
            "quizzes_last_30_days": len(recent_quizzes),
            "conversations_last_30_days": len(recent_conversations)
        },
        "ai_insights": analysis_data
    }
