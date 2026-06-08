import logging
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.auth_middleware import get_current_user
from app.models.advanced_roadmap import (
    PendingTask,
    RoadmapDay,
    RoadmapMilestone,
    RoadmapWeek,
    StudyReminder,
    StudyTimetable,
)
from app.models.conversation import Conversation, Message
from app.models.learning_analytics import ChatActivity, SubjectAnalytics, UserLearningProgress
from app.models.quiz import Quiz, QuizAnswer, QuizAttempt, QuizQuestion
from app.models.roadmap import Roadmap, RoadmapTopic
from app.models.student_intelligence import (
    Achievement,
    LearningRecommendation,
    PDFDocument,
    StudentProfile,
    StudySession,
    TopicPerformance,
)
from app.models.user import User
from app.utils.time import utc_now

logger = logging.getLogger("ai-tutor")
router = APIRouter(prefix="/api/settings", tags=["Settings"])


def _delete(query) -> int:
    return query.delete(synchronize_session=False)


def _reset_dashboard_analytics(db: Session, user_id: int) -> dict[str, int]:
    return {
        "subject_analytics": _delete(db.query(SubjectAnalytics).filter(SubjectAnalytics.user_id == user_id)),
        "learning_progress": _delete(db.query(UserLearningProgress).filter(UserLearningProgress.user_id == user_id)),
    }


def _reset_quiz_history(db: Session, user_id: int) -> dict[str, int]:
    attempt_ids = db.query(QuizAttempt.id).filter(QuizAttempt.user_id == user_id).subquery()
    quiz_ids = db.query(Quiz.id).filter(Quiz.user_id == user_id).subquery()
    question_ids = db.query(QuizQuestion.id).filter(QuizQuestion.quiz_id.in_(quiz_ids)).subquery()

    counts = {
        "quiz_answers": _delete(
            db.query(QuizAnswer).filter(
                or_(
                    QuizAnswer.attempt_id.in_(attempt_ids),
                    QuizAnswer.question_id.in_(question_ids),
                )
            )
        ),
        "quiz_attempts": _delete(db.query(QuizAttempt).filter(QuizAttempt.user_id == user_id)),
        "quiz_questions": _delete(db.query(QuizQuestion).filter(QuizQuestion.quiz_id.in_(quiz_ids))),
        "quizzes": _delete(db.query(Quiz).filter(Quiz.user_id == user_id)),
    }

    counts["topic_performances_removed"] = _delete(
        db.query(TopicPerformance).filter(
            TopicPerformance.user_id == user_id,
            TopicPerformance.quiz_attempts > 0,
            TopicPerformance.chat_questions_asked == 0,
        )
    )
    counts["topic_performances_updated"] = db.query(TopicPerformance).filter(
        TopicPerformance.user_id == user_id,
        TopicPerformance.quiz_attempts > 0,
    ).update(
        {
            "quiz_attempts": 0,
            "quiz_avg_score": 0.0,
            "quiz_best_score": 0.0,
            "quiz_last_score": None,
            "last_updated_at": utc_now(),
        },
        synchronize_session=False,
    )
    counts.update(_reset_dashboard_analytics(db, user_id))
    return counts


def _reset_chatbot_history(db: Session, user_id: int) -> dict[str, int]:
    conversation_ids = db.query(Conversation.id).filter(Conversation.user_id == user_id).subquery()

    counts = {
        "messages": _delete(db.query(Message).filter(Message.conversation_id.in_(conversation_ids))),
        "conversations": _delete(db.query(Conversation).filter(Conversation.user_id == user_id)),
        "chat_activities": _delete(db.query(ChatActivity).filter(ChatActivity.user_id == user_id)),
    }
    counts["topic_performances_removed"] = _delete(
        db.query(TopicPerformance).filter(
            TopicPerformance.user_id == user_id,
            TopicPerformance.chat_questions_asked > 0,
            TopicPerformance.quiz_attempts == 0,
        )
    )
    counts["topic_performances_updated"] = db.query(TopicPerformance).filter(
        TopicPerformance.user_id == user_id,
        TopicPerformance.chat_questions_asked > 0,
    ).update(
        {
            "chat_questions_asked": 0,
            "last_asked_at": None,
            "last_updated_at": utc_now(),
        },
        synchronize_session=False,
    )
    counts.update(_reset_dashboard_analytics(db, user_id))
    return counts


def _reset_roadmap_history(db: Session, user_id: int) -> dict[str, int]:
    roadmap_ids = db.query(Roadmap.id).filter(Roadmap.user_id == user_id).subquery()
    week_ids = db.query(RoadmapWeek.id).filter(RoadmapWeek.roadmap_id.in_(roadmap_ids)).subquery()

    counts = {
        "pending_tasks": _delete(db.query(PendingTask).filter(PendingTask.user_id == user_id)),
        "study_reminders": _delete(db.query(StudyReminder).filter(StudyReminder.user_id == user_id)),
        "roadmap_days": _delete(db.query(RoadmapDay).filter(RoadmapDay.week_id.in_(week_ids))),
        "roadmap_weeks": _delete(db.query(RoadmapWeek).filter(RoadmapWeek.roadmap_id.in_(roadmap_ids))),
        "roadmap_milestones": _delete(db.query(RoadmapMilestone).filter(RoadmapMilestone.roadmap_id.in_(roadmap_ids))),
        "roadmap_topics": _delete(db.query(RoadmapTopic).filter(RoadmapTopic.roadmap_id.in_(roadmap_ids))),
        "roadmaps": _delete(db.query(Roadmap).filter(Roadmap.user_id == user_id)),
        "study_timetables": _delete(db.query(StudyTimetable).filter(StudyTimetable.user_id == user_id)),
    }
    counts.update(_reset_dashboard_analytics(db, user_id))
    return counts


def _reset_learning_progress(db: Session, user_id: int) -> dict[str, int]:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    counts = {
        "learning_progress": _delete(db.query(UserLearningProgress).filter(UserLearningProgress.user_id == user_id)),
        "study_sessions": _delete(db.query(StudySession).filter(StudySession.user_id == user_id)),
        "achievements": _delete(db.query(Achievement).filter(Achievement.user_id == user_id)),
        "recommendations": _delete(db.query(LearningRecommendation).filter(LearningRecommendation.user_id == user_id)),
    }

    if profile:
        profile.total_study_time_minutes = 0
        profile.study_streak_days = 0
        profile.last_study_date = None
        profile.total_sessions = 0
        profile.weak_topics = "[]"
        profile.strong_topics = "[]"
        profile.mastered_topics = "[]"
        profile.recommended_topics = "[]"
        profile.learning_style = "balanced"
        profile.difficulty_preference = "medium"
        profile.avg_session_length_minutes = 0.0
        profile.motivation_level = "medium"
        profile.engagement_score = 50.0
        profile.last_helena_message = None
        profile.ai_insights = "{}"
        profile.improvement_areas = "[]"
        profile.achievement_badges = "[]"
        profile.updated_at = utc_now()
        counts["student_profile"] = 1
    else:
        counts["student_profile"] = 0

    return counts


def _reset_user_preferences(db: Session, user: User) -> dict[str, int]:
    user.full_name = None
    user.grade_class = None
    user.favorite_subject = None
    user.learning_preferences = None
    user.updated_at = utc_now()
    return {"user_preferences": 1}


def _reset_performance_analytics(db: Session, user_id: int) -> dict[str, int]:
    counts = {
        "topic_performances": _delete(db.query(TopicPerformance).filter(TopicPerformance.user_id == user_id)),
        "subject_analytics": _delete(db.query(SubjectAnalytics).filter(SubjectAnalytics.user_id == user_id)),
    }
    counts.update(_reset_dashboard_analytics(db, user_id))
    return counts


def _reset_everything(db: Session, user: User) -> dict[str, int]:
    counts: dict[str, int] = {}
    for reset in (
        _reset_quiz_history,
        _reset_chatbot_history,
        _reset_roadmap_history,
        _reset_learning_progress,
        _reset_performance_analytics,
        _reset_dashboard_analytics,
    ):
        for key, value in reset(db, user.id).items():
            counts[key] = counts.get(key, 0) + value

    counts["pdf_documents"] = _delete(db.query(PDFDocument).filter(PDFDocument.user_id == user.id))
    counts.update(_reset_user_preferences(db, user))
    return counts


def _invalidate_reset_caches(user_id: int) -> None:
    try:
        from app.services.cache_service import clear_cache_pattern

        for pattern in (
            f"roadmap:{user_id}",
            f"roadmap_list:{user_id}",
            f"student_profile:{user_id}",
            f"timetable:{user_id}",
        ):
            clear_cache_pattern(pattern)
    except Exception as exc:
        logger.warning("Reset cache invalidation failed for user=%s: %s", user_id, exc)


def _user_payload(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "grade_class": user.grade_class,
        "favorite_subject": user.favorite_subject,
    }


RESET_HANDLERS: dict[str, Callable[[Session, User], dict[str, int]]] = {
    "dashboard-analytics": lambda db, user: _reset_dashboard_analytics(db, user.id),
    "quiz-history": lambda db, user: _reset_quiz_history(db, user.id),
    "chatbot-history": lambda db, user: _reset_chatbot_history(db, user.id),
    "roadmap-history": lambda db, user: _reset_roadmap_history(db, user.id),
    "learning-progress": lambda db, user: _reset_learning_progress(db, user.id),
    "user-preferences": _reset_user_preferences,
    "performance-analytics": lambda db, user: _reset_performance_analytics(db, user.id),
    "everything": _reset_everything,
}


@router.post("/reset/{section}")
def reset_settings_section(
    section: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    handler = RESET_HANDLERS.get(section)
    if not handler:
        raise HTTPException(status_code=404, detail="Reset section not found")

    try:
        counts = handler(db, current_user)
        db.commit()
        db.refresh(current_user)
        _invalidate_reset_caches(current_user.id)
        return {
            "message": "Reset completed successfully",
            "section": section,
            "counts": counts,
            "user": _user_payload(current_user),
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        logger.exception("Settings reset failed user=%s section=%s: %s", current_user.id, section, exc)
        raise HTTPException(
            status_code=500,
            detail="Could not reset this data. Please try again.",
        ) from exc
