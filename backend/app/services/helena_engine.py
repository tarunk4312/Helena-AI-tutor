"""Helena Intelligence Engine - The central brain connecting all platform features."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.models.user import User
from app.models.quiz import QuizAttempt, Quiz
from app.models.conversation import Conversation, Message
from app.models.roadmap import Roadmap, RoadmapTopic
from app.models.student_intelligence import (
    StudentProfile, TopicPerformance, StudySession,
    Achievement, LearningRecommendation, PDFDocument
)
from app.utils.time import utc_now

logger = logging.getLogger("ai-tutor")

# ─── Achievement definitions ────────────────────────────────────────────────

ACHIEVEMENTS = {
    "first_quiz": {"name": "Quiz Starter", "desc": "Completed your first quiz", "icon": "fa-star", "color": "#f59e0b"},
    "perfect_score": {"name": "Perfect Score", "desc": "Scored 100% on a quiz", "icon": "fa-trophy", "color": "#10b981"},
    "streak_3": {"name": "3-Day Streak", "desc": "Studied 3 days in a row", "icon": "fa-fire", "color": "#ef4444"},
    "streak_7": {"name": "Week Warrior", "desc": "Studied 7 days in a row", "icon": "fa-crown", "color": "#f59e0b"},
    "quiz_master": {"name": "Quiz Master", "desc": "Completed 10 quizzes", "icon": "fa-graduation-cap", "color": "#6366f1"},
    "improver": {"name": "On the Rise", "desc": "Improved score by 20+ points", "icon": "fa-arrow-up", "color": "#10b981"},
    "first_roadmap": {"name": "Pathfinder", "desc": "Created your first learning roadmap", "icon": "fa-map", "color": "#3b82f6"},
    "topic_master": {"name": "Topic Master", "desc": "Mastered a topic with 90%+ score", "icon": "fa-brain", "color": "#a855f7"},
    "chat_explorer": {"name": "Curious Mind", "desc": "Asked 20 questions to Helena", "icon": "fa-comments", "color": "#06b6d4"},
    "consistent": {"name": "Consistent Learner", "desc": "Completed 5 quizzes in a week", "icon": "fa-calendar-check", "color": "#10b981"},
}


# ─── Profile management ──────────────────────────────────────────────────────

def get_or_create_profile(db: Session, user_id: int) -> StudentProfile:
    """Get or create the student intelligence profile for a user."""
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    if not profile:
        profile = StudentProfile(user_id=user_id)
        db.add(profile)
        db.flush()
    return profile


def _load_json(value: str | None, default) -> list | dict:
    if not value:
        return default
    try:
        return json.loads(value)
    except Exception:
        return default


def _dump_json(value) -> str:
    return json.dumps(value, ensure_ascii=False)


# ─── Core intelligence sync ──────────────────────────────────────────────────

def sync_student_intelligence(db: Session, user_id: int) -> StudentProfile:
    """
    Full sync of student intelligence from all data sources.
    Called after quiz completion, roadmap creation, and periodically.
    """
    profile = get_or_create_profile(db, user_id)

    # Gather all quiz attempts
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id, QuizAttempt.completed.is_(True))
        .order_by(QuizAttempt.completed_at.desc())
        .all()
    )

    # Gather conversations
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id)
        .all()
    )

    # Update topic performances
    _update_topic_performances(db, profile, attempts)

    # Update weak/strong topics
    _update_topic_lists(db, profile)

    # Update study streak
    _update_study_streak(db, profile, attempts, conversations)

    # Update engagement score
    _update_engagement(db, profile, attempts, conversations)

    # Check and award achievements
    _check_achievements(db, profile, attempts, conversations)

    # Generate recommendations
    _generate_recommendations(db, user_id, profile)

    profile.updated_at = utc_now()
    db.commit()
    db.refresh(profile)
    return profile


def _update_topic_performances(db: Session, profile: StudentProfile, attempts: list) -> None:
    """Update per-topic performance records from quiz attempts."""
    topic_data: dict[str, dict] = {}

    for attempt in attempts:
        if not attempt.quiz:
            continue
        subject = attempt.quiz.subject or "General"
        topic = attempt.quiz.topic or attempt.quiz.subject or "General"
        key = f"{subject}::{topic}"
        if key not in topic_data:
            topic_data[key] = {"scores": [], "subject": subject, "topic": topic}
        topic_data[key]["scores"].append(float(attempt.score or 0))

    for _key, data in topic_data.items():
        topic = data["topic"]
        subject = data["subject"]
        scores = data["scores"]
        avg = sum(scores) / len(scores) if scores else 0
        best = max(scores) if scores else 0
        last = scores[0] if scores else None  # most recent first

        # Determine mastery level
        if avg >= 90:
            mastery = 4
            label = "mastered"
        elif avg >= 75:
            mastery = 3
            label = "proficient"
        elif avg >= 55:
            mastery = 2
            label = "learning"
        elif avg > 0:
            mastery = 1
            label = "struggling"
        else:
            mastery = 0
            label = "unknown"

        # Determine trend
        if len(scores) >= 3:
            recent = sum(scores[:2]) / 2
            older = sum(scores[2:min(5, len(scores))]) / len(scores[2:min(5, len(scores))])
            if recent > older + 5:
                trend = "improving"
            elif recent < older - 5:
                trend = "declining"
            else:
                trend = "stable"
        else:
            trend = "stable"

        tp = db.query(TopicPerformance).filter(
            TopicPerformance.profile_id == profile.id,
            TopicPerformance.topic == topic
        ).first()

        if not tp:
            tp = TopicPerformance(
                profile_id=profile.id,
                user_id=profile.user_id,
                topic=topic,
                subject=subject,
            )
            db.add(tp)
        elif not tp.subject:
            tp.subject = subject

        tp.quiz_attempts = len(scores)
        tp.quiz_avg_score = round(avg, 1)
        tp.quiz_best_score = round(best, 1)
        tp.quiz_last_score = round(last, 1) if last is not None else None
        tp.mastery_level = mastery
        tp.mastery_label = label
        tp.trend = trend
        tp.needs_revision = avg < 65
        tp.revision_priority = 3 if avg < 50 else (2 if avg < 65 else 0)
        tp.last_updated_at = utc_now()


def _update_topic_lists(db: Session, profile: StudentProfile) -> None:
    """Rebuild weak/strong/mastered topic lists from TopicPerformance records."""
    performances = db.query(TopicPerformance).filter(
        TopicPerformance.profile_id == profile.id
    ).all()

    weak = [tp.topic for tp in performances if tp.mastery_level <= 1 and tp.quiz_attempts > 0]
    strong = [tp.topic for tp in performances if tp.mastery_level == 3]
    mastered = [tp.topic for tp in performances if tp.mastery_level == 4]
    needs_revision = sorted(
        [tp for tp in performances if tp.needs_revision],
        key=lambda x: x.revision_priority, reverse=True
    )
    recommended = [tp.topic for tp in needs_revision[:5]]

    profile.weak_topics = _dump_json(weak[:10])
    profile.strong_topics = _dump_json(strong[:10])
    profile.mastered_topics = _dump_json(mastered[:10])
    profile.recommended_topics = _dump_json(recommended)


def _update_study_streak(db: Session, profile: StudentProfile, attempts: list, conversations: list) -> None:
    """Calculate study streak from recent activity."""
    activity_dates: set[str] = set()
    for a in attempts:
        if a.completed_at:
            activity_dates.add(a.completed_at.strftime("%Y-%m-%d"))
    for c in conversations:
        if c.created_at:
            activity_dates.add(c.created_at.strftime("%Y-%m-%d"))

    if not activity_dates:
        return

    today = utc_now().date()
    streak = 0
    check_date = today
    while check_date.strftime("%Y-%m-%d") in activity_dates:
        streak += 1
        check_date -= timedelta(days=1)

    profile.study_streak_days = streak
    profile.last_study_date = utc_now()
    profile.total_sessions = len(attempts) + len(conversations)


def _update_engagement(db: Session, profile: StudentProfile, attempts: list, conversations: list) -> None:
    """Calculate engagement score 0-100."""
    score = 0.0
    if attempts:
        avg = sum(float(a.score or 0) for a in attempts) / len(attempts)
        score += min(avg * 0.4, 40)
    if conversations:
        score += min(len(conversations) * 2, 20)
    if profile.study_streak_days:
        score += min(profile.study_streak_days * 3, 20)
    if len(attempts) >= 5:
        score += 10
    if len(attempts) >= 10:
        score += 10
    profile.engagement_score = round(min(score, 100), 1)
    if score >= 70:
        profile.motivation_level = "high"
    elif score >= 40:
        profile.motivation_level = "medium"
    else:
        profile.motivation_level = "low"


def _check_achievements(db: Session, profile: StudentProfile, attempts: list, conversations: list) -> None:
    """Award achievements based on student activity."""
    existing = {a.badge_id for a in db.query(Achievement).filter(Achievement.profile_id == profile.id).all()}

    def award(badge_id: str, context: str = ""):
        if badge_id in existing:
            return
        meta = ACHIEVEMENTS.get(badge_id, {})
        ach = Achievement(
            profile_id=profile.id,
            user_id=profile.user_id,
            badge_id=badge_id,
            badge_name=meta.get("name", badge_id),
            badge_description=meta.get("desc", ""),
            badge_icon=meta.get("icon", "fa-trophy"),
            badge_color=meta.get("color", "#f59e0b"),
            context=context,
        )
        db.add(ach)
        existing.add(badge_id)

    completed = [a for a in attempts if a.completed]
    if completed:
        award("first_quiz", "Completed first quiz")
    if any(a.score == 100 for a in completed):
        award("perfect_score", "Scored 100%")
    if len(completed) >= 10:
        award("quiz_master", f"Completed {len(completed)} quizzes")
    if profile.study_streak_days >= 3:
        award("streak_3", "3-day streak")
    if profile.study_streak_days >= 7:
        award("streak_7", "7-day streak")

    # Check improvement
    if len(completed) >= 4:
        recent_avg = sum(a.score for a in completed[:2]) / 2
        older_avg = sum(a.score for a in completed[2:4]) / 2
        if recent_avg - older_avg >= 20:
            award("improver", f"Improved from {older_avg:.0f}% to {recent_avg:.0f}%")

    # Chat explorer
    total_msgs = sum(
        db.query(Message).filter(
            Message.conversation_id == c.id, Message.role == "user"
        ).count()
        for c in conversations[:10]
    )
    if total_msgs >= 20:
        award("chat_explorer", f"Asked {total_msgs} questions")

    # Roadmap
    roadmap_count = db.query(Roadmap).filter(Roadmap.user_id == profile.user_id).count()
    if roadmap_count >= 1:
        award("first_roadmap", "Created first roadmap")

    # Topic mastery
    mastered = _load_json(profile.mastered_topics, [])
    if mastered:
        award("topic_master", f"Mastered: {mastered[0]}")

    # Weekly consistency
    week_ago = utc_now() - timedelta(days=7)
    weekly = [a for a in completed if a.completed_at and a.completed_at > week_ago]
    if len(weekly) >= 5:
        award("consistent", f"{len(weekly)} quizzes this week")


def _generate_recommendations(db: Session, user_id: int, profile: StudentProfile) -> None:
    """Generate fresh AI recommendations based on current performance."""
    # Clear old non-completed recommendations
    db.query(LearningRecommendation).filter(
        LearningRecommendation.user_id == user_id,
        LearningRecommendation.is_completed.is_(False),
        LearningRecommendation.is_dismissed.is_(False),
    ).delete()

    weak = _load_json(profile.weak_topics, [])
    recommended = _load_json(profile.recommended_topics, [])

    recs = []
    for topic in weak[:3]:
        recs.append(LearningRecommendation(
            user_id=user_id,
            recommendation_type="quiz",
            title=f"Practice Quiz: {topic}",
            description=f"Your score in {topic} needs improvement. Take a focused quiz to strengthen your understanding.",
            subject=topic,
            topic=topic,
            priority=3,
            action_data=json.dumps({"action": "generate_quiz", "topic": topic, "difficulty": "easy"}),
        ))

    for topic in recommended[:2]:
        recs.append(LearningRecommendation(
            user_id=user_id,
            recommendation_type="topic_review",
            title=f"Review: {topic}",
            description=f"Helena recommends revisiting {topic} to reinforce your knowledge.",
            subject=topic,
            topic=topic,
            priority=2,
            action_data=json.dumps({"action": "ask_helena", "topic": topic}),
        ))

    if profile.study_streak_days == 0:
        recs.append(LearningRecommendation(
            user_id=user_id,
            recommendation_type="chat",
            title="Resume Your Learning",
            description="You haven't studied recently. Helena is ready to help you get back on track.",
            priority=2,
            action_data=json.dumps({"action": "open_chat"}),
        ))

    for rec in recs:
        db.add(rec)


# ─── Rich student context for Helena's chat ─────────────────────────────────

def build_rich_student_context(db: Session, user_id: int) -> dict:
    """Build a comprehensive student context for Helena's personalized responses."""
    from app.models.user import User
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return {}

    profile = get_or_create_profile(db, user_id)

    # Recent quiz attempts
    recent_attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id, QuizAttempt.completed.is_(True))
        .order_by(QuizAttempt.completed_at.desc())
        .limit(5)
        .all()
    )

    # Active roadmap
    roadmap = (
        db.query(Roadmap)
        .filter(Roadmap.user_id == user_id)
        .order_by(Roadmap.created_at.desc())
        .first()
    )

    roadmap_info = None
    if roadmap:
        topics = roadmap.topics
        completed_count = sum(1 for t in topics if t.is_completed)
        roadmap_info = {
            "subject": roadmap.subject,
            "progress": f"{completed_count}/{len(topics)} topics",
            "level": roadmap.current_level,
        }

    # Achievements
    achievements = db.query(Achievement).filter(
        Achievement.profile_id == profile.id
    ).order_by(Achievement.earned_at.desc()).limit(5).all()

    # Recommendations
    recs = db.query(LearningRecommendation).filter(
        LearningRecommendation.user_id == user_id,
        LearningRecommendation.is_completed.is_(False),
        LearningRecommendation.is_dismissed.is_(False),
    ).order_by(LearningRecommendation.priority.desc()).limit(3).all()

    return {
        "name": user.full_name or user.username,
        "grade": user.grade_class or "Not specified",
        "favorite_subject": user.favorite_subject or "Not specified",
        "weak_topics": _load_json(profile.weak_topics, []),
        "strong_topics": _load_json(profile.strong_topics, []),
        "mastered_topics": _load_json(profile.mastered_topics, []),
        "recommended_topics": _load_json(profile.recommended_topics, []),
        "study_streak": profile.study_streak_days,
        "engagement_score": profile.engagement_score,
        "motivation_level": profile.motivation_level,
        "total_sessions": profile.total_sessions,
        "recent_quiz_scores": [
            {"topic": a.quiz.subject if a.quiz else "General", "score": a.score}
            for a in recent_attempts
        ],
        "roadmap": roadmap_info,
        "achievements": [a.badge_name for a in achievements],
        "top_recommendations": [r.title for r in recs],
        "learning_style": profile.learning_style,
        "difficulty_preference": profile.difficulty_preference,
    }


def get_helena_motivation_message(profile: StudentProfile) -> str:
    """Generate a contextual motivational message from Helena."""
    streak = profile.study_streak_days
    engagement = profile.engagement_score
    weak = _load_json(profile.weak_topics, [])
    mastered = _load_json(profile.mastered_topics, [])

    if streak >= 7:
        return f"Incredible! You've been studying for {streak} days straight. You're building real momentum!"
    if streak >= 3:
        return f"Great consistency! {streak} days in a row — keep this up and you'll see major improvement."
    if mastered:
        return f"You've mastered {mastered[0]}! That's real progress. Let's tackle the next challenge."
    if weak:
        return f"I noticed {weak[0]} needs some work. Let's focus there today — I'll guide you through it."
    if engagement < 30:
        return "I'm here whenever you're ready. Even 15 minutes of focused study makes a difference!"
    return "You're making great progress. Keep asking questions — that's how real learning happens."


def record_study_session(
    db: Session,
    user_id: int,
    session_type: str,
    subject: Optional[str] = None,
    topic: Optional[str] = None,
    score: Optional[float] = None,
    questions_answered: int = 0,
    correct_answers: int = 0,
    duration_minutes: int = 0,
    mood: str = "neutral",
) -> None:
    """Record a study session for analytics."""
    profile = get_or_create_profile(db, user_id)
    session = StudySession(
        profile_id=profile.id,
        user_id=user_id,
        session_type=session_type,
        subject=subject,
        topic=topic,
        score=score,
        questions_answered=questions_answered,
        correct_answers=correct_answers,
        duration_minutes=duration_minutes,
        mood_detected=mood,
        ended_at=utc_now(),
    )
    db.add(session)
    profile.total_study_time_minutes = (profile.total_study_time_minutes or 0) + duration_minutes
    db.flush()


def get_adaptive_difficulty(db: Session, user_id: int, topic: str) -> str:
    """Determine the best quiz difficulty for a student on a given topic."""
    tp = db.query(TopicPerformance).filter(
        TopicPerformance.user_id == user_id,
        TopicPerformance.topic.ilike(f"%{topic}%"),
    ).first()

    if not tp or tp.quiz_attempts == 0:
        return "medium"
    if tp.quiz_avg_score >= 80:
        return "hard"
    if tp.quiz_avg_score < 50:
        return "easy"
    return "medium"


def get_student_summary_for_dashboard(db: Session, user_id: int) -> dict:
    """Get a complete student summary for the dashboard."""
    profile = get_or_create_profile(db, user_id)
    achievements = db.query(Achievement).filter(
        Achievement.profile_id == profile.id
    ).order_by(Achievement.earned_at.desc()).all()

    recs = db.query(LearningRecommendation).filter(
        LearningRecommendation.user_id == user_id,
        LearningRecommendation.is_completed.is_(False),
        LearningRecommendation.is_dismissed.is_(False),
    ).order_by(LearningRecommendation.priority.desc()).limit(5).all()

    topic_perfs = db.query(TopicPerformance).filter(
        TopicPerformance.profile_id == profile.id
    ).order_by(TopicPerformance.last_updated_at.desc()).all()

    sessions = db.query(StudySession).filter(
        StudySession.profile_id == profile.id
    ).order_by(StudySession.started_at.desc()).limit(10).all()

    return {
        "profile": {
            "weak_topics": _load_json(profile.weak_topics, []),
            "strong_topics": _load_json(profile.strong_topics, []),
            "mastered_topics": _load_json(profile.mastered_topics, []),
            "recommended_topics": _load_json(profile.recommended_topics, []),
            "study_streak": profile.study_streak_days,
            "engagement_score": profile.engagement_score,
            "motivation_level": profile.motivation_level,
            "total_study_time": profile.total_study_time_minutes,
            "learning_style": profile.learning_style,
            "difficulty_preference": profile.difficulty_preference,
            "motivation_message": get_helena_motivation_message(profile),
        },
        "achievements": [
            {
                "id": a.badge_id,
                "name": a.badge_name,
                "description": a.badge_description,
                "icon": a.badge_icon,
                "color": a.badge_color,
                "earned_at": str(a.earned_at),
            }
            for a in achievements
        ],
        "recommendations": [
            {
                "id": r.id,
                "type": r.recommendation_type,
                "title": r.title,
                "description": r.description,
                "priority": r.priority,
                "action_data": _load_json(r.action_data, {}),
            }
            for r in recs
        ],
        "topic_performances": [
            {
                "topic": tp.topic,
                "subject": tp.subject,
                "avg_score": tp.quiz_avg_score,
                "best_score": tp.quiz_best_score,
                "attempts": tp.quiz_attempts,
                "mastery": tp.mastery_label,
                "trend": tp.trend,
                "needs_revision": tp.needs_revision,
            }
            for tp in topic_perfs
        ],
        "recent_sessions": [
            {
                "type": s.session_type,
                "subject": s.subject,
                "score": s.score,
                "duration": s.duration_minutes,
                "started_at": str(s.started_at),
            }
            for s in sessions
        ],
    }
