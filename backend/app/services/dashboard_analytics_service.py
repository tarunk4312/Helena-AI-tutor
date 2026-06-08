"""Unified dashboard analytics across quiz, chat, and roadmap modules."""

from __future__ import annotations

import json
import logging
import re
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, Message
from app.models.learning_analytics import ChatActivity, SubjectAnalytics, UserLearningProgress
from app.models.quiz import QuizAttempt, QuizAnswer
from app.models.roadmap import RoadmapTopic, Roadmap
from app.models.student_intelligence import TopicPerformance
from app.utils.performance import score_trend
from app.utils.time import utc_now

logger = logging.getLogger("ai-tutor")


def _load_json(value: str | None, default):
    if not value:
        return default
    try:
        return json.loads(value)
    except Exception:
        return default


def _dump_json(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def extract_topic_from_message(message: str, subject: str | None = None) -> str:
    """Lightweight topic extraction from a chat message."""
    text = (message or "").strip()
    if not text:
        return subject or "General discussion"

    patterns = [
        r"(?:explain|teach|help (?:me )?(?:with|understand)|what is|how does|define)\s+(.{5,80})",
        r"(?:topic|chapter|unit|lesson)[:\s]+(.{5,80})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            topic = match.group(1).strip().rstrip("?.!")
            if len(topic) >= 4:
                return topic[:200]

    # Use first meaningful sentence fragment
    cleaned = re.sub(r"\s+", " ", text)[:120]
    if len(cleaned) > 15:
        return cleaned
    return subject or "General discussion"


def record_chat_activity(
    db: Session,
    user_id: int,
    message: str,
    subject: str | None = None,
) -> None:
    """Record chatbot interaction for dashboard analytics."""
    from app.services.helena_engine import get_or_create_profile

    resolved_subject = (subject or "General").strip()[:100] or "General"
    topic = extract_topic_from_message(message, resolved_subject)

    row = db.query(ChatActivity).filter(
        ChatActivity.user_id == user_id,
        ChatActivity.subject == resolved_subject,
        ChatActivity.topic == topic,
    ).first()

    if not row:
        row = ChatActivity(
            user_id=user_id,
            subject=resolved_subject,
            topic=topic,
            message_count=0,
        )
        db.add(row)

    row.message_count = (row.message_count or 0) + 1
    row.last_asked_at = utc_now()

    profile = get_or_create_profile(db, user_id)
    tp = db.query(TopicPerformance).filter(
        TopicPerformance.profile_id == profile.id,
        TopicPerformance.topic == topic,
    ).first()
    if not tp:
        tp = TopicPerformance(
            profile_id=profile.id,
            user_id=user_id,
            topic=topic,
            subject=resolved_subject,
        )
        db.add(tp)

    tp.chat_questions_asked = (tp.chat_questions_asked or 0) + 1
    tp.last_asked_at = utc_now()
    db.flush()
    logger.info("Chat activity recorded: user=%s subject=%s topic=%s", user_id, resolved_subject, topic[:50])


def _sync_subject_analytics(db: Session, user_id: int) -> list[SubjectAnalytics]:
    """Rebuild per-subject analytics from quiz and chat data."""
    subjects: dict[str, dict] = {}

    quiz_attempts = db.query(QuizAttempt).filter(
        QuizAttempt.user_id == user_id,
        QuizAttempt.completed.is_(True),
    ).all()

    for attempt in quiz_attempts:
        if not attempt.quiz:
            continue
        subj = (attempt.quiz.subject or "General").strip()
        if subj not in subjects:
            subjects[subj] = {
                "quiz_scores": [],
                "quiz_correct": 0,
                "quiz_total": 0,
                "chat_messages": 0,
                "chat_sessions": 0,
                "topics_completed": 0,
                "last_activity": attempt.completed_at,
            }
        subjects[subj]["quiz_scores"].append(float(attempt.score or 0))
        subjects[subj]["quiz_correct"] += attempt.correct_answers or 0
        subjects[subj]["quiz_total"] += attempt.total_questions or 0
        if attempt.completed_at and (
            not subjects[subj]["last_activity"]
            or attempt.completed_at > subjects[subj]["last_activity"]
        ):
            subjects[subj]["last_activity"] = attempt.completed_at

    chat_rows = db.query(ChatActivity).filter(ChatActivity.user_id == user_id).all()
    for row in chat_rows:
        subj = row.subject or "General"
        if subj not in subjects:
            subjects[subj] = {
                "quiz_scores": [],
                "quiz_correct": 0,
                "quiz_total": 0,
                "chat_messages": 0,
                "chat_sessions": 0,
                "topics_completed": 0,
                "last_activity": row.last_asked_at,
            }
        subjects[subj]["chat_messages"] += row.message_count or 0
        subjects[subj]["chat_sessions"] += 1
        if row.last_asked_at and (
            not subjects[subj]["last_activity"]
            or row.last_asked_at > subjects[subj]["last_activity"]
        ):
            subjects[subj]["last_activity"] = row.last_asked_at

    # Roadmap completed topics by subject
    roadmaps = db.query(Roadmap).filter(Roadmap.user_id == user_id).all()
    for roadmap in roadmaps:
        subj = (roadmap.subject or "General").strip()
        completed = db.query(RoadmapTopic).filter(
            RoadmapTopic.roadmap_id == roadmap.id,
            RoadmapTopic.is_completed.is_(True),
        ).count()
        if subj not in subjects:
            subjects[subj] = {
                "quiz_scores": [],
                "quiz_correct": 0,
                "quiz_total": 0,
                "chat_messages": 0,
                "chat_sessions": 0,
                "topics_completed": 0,
                "last_activity": None,
            }
        subjects[subj]["topics_completed"] += completed

    results: list[SubjectAnalytics] = []
    for subj, data in subjects.items():
        scores = data["quiz_scores"]
        avg = sum(scores) / len(scores) if scores else 0.0
        accuracy = (
            (data["quiz_correct"] / data["quiz_total"] * 100)
            if data["quiz_total"] > 0
            else 0.0
        )
        trend = score_trend(scores) if scores else "stable"

        chat_weight = min(30, data["chat_messages"] * 2)
        quiz_weight = min(50, len(scores) * 10)
        topic_weight = min(20, data["topics_completed"] * 5)
        progress_pct = min(100.0, chat_weight + quiz_weight + topic_weight + (avg * 0.2))

        if avg >= 80:
            status = "strong"
        elif avg > 0 and avg < 60:
            status = "weak"
        elif trend == "improving":
            status = "improving"
        else:
            status = "neutral"

        row = db.query(SubjectAnalytics).filter(
            SubjectAnalytics.user_id == user_id,
            SubjectAnalytics.subject == subj,
        ).first()
        if not row:
            row = SubjectAnalytics(user_id=user_id, subject=subj)
            db.add(row)

        row.quiz_attempts = len(scores)
        row.quiz_avg_score = round(avg, 1)
        row.quiz_accuracy = round(accuracy, 1)
        row.chat_sessions = data["chat_sessions"]
        row.chat_messages = data["chat_messages"]
        row.topics_completed = data["topics_completed"]
        row.learning_progress_pct = round(progress_pct, 1)
        row.status = status
        row.trend = trend
        row.needs_improvement = avg < 65 and len(scores) > 0
        row.last_activity_at = data["last_activity"] or utc_now()
        results.append(row)

    db.flush()
    return results


def _get_weak_concepts_from_quizzes(db: Session, user_id: int, limit: int = 10) -> list[dict]:
    """Analyze wrong answers for weak concepts."""
    wrong = (
        db.query(QuizAnswer)
        .join(QuizAnswer.attempt)
        .join(QuizAnswer.question)
        .filter(
            QuizAttempt.user_id == user_id,
            QuizAttempt.completed.is_(True),
            QuizAnswer.is_correct.is_(False),
        )
        .order_by(QuizAnswer.answered_at.desc())
        .limit(50)
        .all()
    )

    concepts: dict[str, dict] = {}
    for ans in wrong:
        q = ans.question
        if not q:
            continue
        key = q.subtopic_tag or q.question_text[:80]
        if key not in concepts:
            concepts[key] = {
                "concept": key,
                "subject": ans.attempt.quiz.subject if ans.attempt and ans.attempt.quiz else "General",
                "count": 0,
            }
        concepts[key]["count"] += 1

    ranked = sorted(concepts.values(), key=lambda x: x["count"], reverse=True)
    return ranked[:limit]


def sync_learning_progress(db: Session, user_id: int) -> UserLearningProgress:
    """Full sync of cached user progress snapshot."""
    subject_rows = _sync_subject_analytics(db, user_id)

    quiz_attempts = db.query(QuizAttempt).filter(
        QuizAttempt.user_id == user_id,
        QuizAttempt.completed.is_(True),
    ).all()

    total_quizzes = len(quiz_attempts)
    total_correct = sum(a.correct_answers or 0 for a in quiz_attempts)
    total_questions = sum(a.total_questions or 0 for a in quiz_attempts)
    avg_score = (
        sum(a.score for a in quiz_attempts) / total_quizzes if total_quizzes else 0.0
    )
    accuracy = (total_correct / total_questions * 100) if total_questions > 0 else 0.0

    total_messages = db.query(Message).join(Conversation).filter(
        Conversation.user_id == user_id,
        Message.role == "user",
    ).count()

    total_conversations = db.query(Conversation).filter(
        Conversation.user_id == user_id
    ).count()

    topics_completed = db.query(RoadmapTopic).join(Roadmap).filter(
        Roadmap.user_id == user_id,
        RoadmapTopic.is_completed.is_(True),
    ).count()

    subjects_studied = list({r.subject for r in subject_rows})
    weak_subjects = [r.subject for r in subject_rows if r.status == "weak" or r.needs_improvement]
    strong_subjects = [r.subject for r in subject_rows if r.status == "strong"]

    chat_topics = (
        db.query(ChatActivity)
        .filter(ChatActivity.user_id == user_id)
        .order_by(ChatActivity.message_count.desc())
        .limit(8)
        .all()
    )
    frequent_topics = [
        {"subject": c.subject, "topic": c.topic, "count": c.message_count}
        for c in chat_topics
    ]

    recommended: list[str] = []
    for subj in weak_subjects[:3]:
        recommended.append(f"Retake a quiz on {subj}")
    for item in frequent_topics[:2]:
        recommended.append(f"Review {item['topic']} ({item['subject']})")
    if not recommended:
        recommended = ["Take a practice quiz", "Ask Helena about a topic you're learning"]

    progress_pct = 0.0
    if subject_rows:
        progress_pct = sum(r.learning_progress_pct for r in subject_rows) / len(subject_rows)

    row = db.query(UserLearningProgress).filter(
        UserLearningProgress.user_id == user_id
    ).first()
    if not row:
        row = UserLearningProgress(user_id=user_id)
        db.add(row)

    row.subjects_studied = _dump_json(subjects_studied)
    row.topics_completed = topics_completed
    row.total_quizzes = total_quizzes
    row.total_chat_messages = total_messages
    row.total_conversations = total_conversations
    row.accuracy_rate = round(accuracy, 1)
    row.average_score = round(avg_score, 1)
    row.learning_progress_pct = round(progress_pct, 1)
    row.weak_subjects = _dump_json(weak_subjects)
    row.strong_subjects = _dump_json(strong_subjects)
    row.recommended_topics = _dump_json(recommended)
    row.frequent_chat_topics = _dump_json(frequent_topics)
    row.last_synced_at = utc_now()

    db.commit()
    db.refresh(row)
    logger.info("Learning progress synced for user=%s quizzes=%s accuracy=%.1f", user_id, total_quizzes, accuracy)
    return row


def build_dashboard_payload(db: Session, user_id: int) -> dict:
    """Build complete dashboard analytics payload."""
    try:
        from app.services.helena_engine import sync_student_intelligence

        sync_student_intelligence(db, user_id)
    except Exception as exc:
        logger.warning("Helena sync during dashboard build failed: %s", exc)

    progress = sync_learning_progress(db, user_id)

    subject_rows = db.query(SubjectAnalytics).filter(
        SubjectAnalytics.user_id == user_id
    ).order_by(SubjectAnalytics.last_activity_at.desc()).all()

    subject_breakdown = [
        {
            "subject": r.subject,
            "average_score": r.quiz_avg_score,
            "accuracy": r.quiz_accuracy,
            "quizzes_taken": r.quiz_attempts,
            "chat_messages": r.chat_messages,
            "chat_sessions": r.chat_sessions,
            "topics_completed": r.topics_completed,
            "learning_progress_pct": r.learning_progress_pct,
            "trend": r.trend,
            "status": r.status,
            "needs_improvement": r.needs_improvement,
        }
        for r in subject_rows
    ]

    recent_quizzes = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id, QuizAttempt.completed.is_(True))
        .order_by(QuizAttempt.completed_at.desc())
        .limit(8)
        .all()
    )

    thirty_days_ago = utc_now() - timedelta(days=30)
    activity_by_week: dict[str, int] = {}
    for attempt in recent_quizzes:
        if attempt.completed_at and attempt.completed_at > thirty_days_ago:
            key = attempt.completed_at.strftime("%Y-%m-%d")
            activity_by_week[key] = activity_by_week.get(key, 0) + 1

    chat_subjects = (
        db.query(ChatActivity.subject, func.sum(ChatActivity.message_count))
        .filter(ChatActivity.user_id == user_id)
        .group_by(ChatActivity.subject)
        .all()
    )

    combined_subjects: dict[str, int] = {}
    for name, count in chat_subjects:
        combined_subjects[name or "General"] = combined_subjects.get(name or "General", 0) + int(count or 0)
    for conv in db.query(Conversation.subject, func.count(Conversation.id)).filter(
        Conversation.user_id == user_id,
        Conversation.subject.isnot(None),
    ).group_by(Conversation.subject).all():
        combined_subjects[conv[0] or "General"] = combined_subjects.get(conv[0] or "General", 0) + conv[1]

    weak_concepts = _get_weak_concepts_from_quizzes(db, user_id)

    return {
        "analytics": {
            "subjects_studied": _load_json(progress.subjects_studied, []),
            "topics_completed": progress.topics_completed,
            "total_quizzes": progress.total_quizzes,
            "total_chat_messages": progress.total_chat_messages,
            "total_conversations": progress.total_conversations,
            "accuracy_rate": progress.accuracy_rate,
            "average_score": progress.average_score,
            "learning_progress_pct": progress.learning_progress_pct,
            "weak_subjects": _load_json(progress.weak_subjects, []),
            "strong_subjects": _load_json(progress.strong_subjects, []),
            "recommended_topics": _load_json(progress.recommended_topics, []),
            "frequent_chat_topics": _load_json(progress.frequent_chat_topics, []),
            "weak_concepts": weak_concepts,
            "subject_breakdown": subject_breakdown,
            "activity_timeline": [
                {"date": k, "quizzes": v} for k, v in sorted(activity_by_week.items())
            ],
            "last_synced_at": str(progress.last_synced_at),
        },
        "subjects": [
            {"name": name, "count": count}
            for name, count in sorted(combined_subjects.items(), key=lambda x: -x[1])
        ],
        "recent_quizzes": [
            {
                "quiz_title": a.quiz.title if a.quiz else "Unknown",
                "subject": a.quiz.subject if a.quiz else "General",
                "topic": a.quiz.topic if a.quiz else None,
                "score": a.score,
                "correct_answers": a.correct_answers,
                "total_questions": a.total_questions,
                "completed_at": str(a.completed_at),
            }
            for a in recent_quizzes
        ],
    }
