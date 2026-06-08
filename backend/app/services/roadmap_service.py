"""Roadmap generation and persistence — fast path, no overwrite of history."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from app.models.roadmap import Roadmap, RoadmapTopic
from app.models.user import User
from app.services.ai_service import generate_roadmap_with_ai, _extract_topics_from_text
from app.utils.performance import build_quiz_performance_data
from app.utils.time import utc_now

logger = logging.getLogger("ai-tutor")


def build_syllabus_analysis_fast(
    pdf_text: str | None,
    subject: str,
    class_grade: str,
    manual_topics: str | None = None,
) -> dict[str, Any]:
    """
    Build syllabus analysis without a slow second AI call.
    Uses manual topics and/or regex PDF extraction only.
    """
    all_topics: list[str] = []
    topic_details: dict[str, dict] = {}

    if manual_topics and manual_topics.strip():
        all_topics = [t.strip() for t in manual_topics.split(",") if t.strip()]

    if pdf_text and len(pdf_text.strip()) > 50:
        extracted = _extract_topics_from_text(pdf_text)
        for name in extracted:
            if name not in all_topics:
                all_topics.append(name)
                topic_details[name] = {
                    "name": name,
                    "chapter": "Syllabus",
                    "difficulty": "medium",
                    "estimated_hours": 3,
                }

    if not all_topics:
        all_topics = ["Core concepts", "Practice and revision"]

    chapters = []
    chunk_size = 5
    for i in range(0, len(all_topics), chunk_size):
        chunk = all_topics[i : i + chunk_size]
        chapters.append(
            {
                "title": f"Section {i // chunk_size + 1}",
                "topics": chunk,
                "difficulty": "medium",
                "estimated_hours": len(chunk) * 3,
            }
        )

    logger.info(
        "Fast syllabus analysis: subject=%s topics=%s (pdf=%s)",
        subject,
        len(all_topics),
        bool(pdf_text),
    )

    return {
        "topics": [
            topic_details.get(
                name,
                {"name": name, "chapter": "General", "difficulty": "medium", "estimated_hours": 3},
            )
            for name in all_topics
        ],
        "chapters": chapters,
        "total_topics": len(all_topics),
        "total_estimated_hours": len(all_topics) * 3,
        "learning_objectives": [f"Master {subject} syllabus topics"],
    }


def create_roadmap_record(
    db: Session,
    user: User,
    *,
    subject: str,
    class_grade: str,
    topics: list[str],
    topic_details: dict[str, dict] | None,
    roadmap_markdown: str,
    exam_date: str | None = None,
    completion_time: str | None = None,
    current_level: str = "Intermediate",
    roadmap_type: str = "manual",
    estimated_hours: int | None = None,
    title: str | None = None,
) -> Roadmap:
    """
    Persist a new roadmap. Never deletes or deactivates existing roadmaps.
    """
    topic_details = topic_details or {}
    est_hours = estimated_hours or max(len(topics) * 3, 12)

    roadmap = Roadmap(
        user_id=user.id,
        subject=subject.strip(),
        title=title or f"{subject.strip()} - {class_grade.strip()}",
        class_grade=class_grade.strip(),
        exam_date=exam_date,
        completion_time=completion_time,
        current_level=current_level or "Intermediate",
        markdown_content=roadmap_markdown,
        estimated_hours=est_hours,
        roadmap_type=roadmap_type,
        total_topics=len(topics),
        completed_topics=0,
        progress_percentage=0.0,
        is_active=True,
        is_archived=False,
    )
    db.add(roadmap)
    db.flush()

    for idx, topic_name in enumerate(topics):
        info = topic_details.get(topic_name, {})
        topic = RoadmapTopic(
            roadmap_id=roadmap.id,
            topic_name=topic_name,
            description=info.get("chapter", ""),
            week_number=(idx // 5) + 1,
            day_number=(idx % 5) + 1,
            order_num=idx,
            difficulty_level=info.get("difficulty", "medium"),
            estimated_hours=info.get("estimated_hours", 3),
            topic_type="learning",
        )
        db.add(topic)

    db.commit()
    db.refresh(roadmap)
    logger.info(
        "Roadmap saved id=%s user=%s subject=%s topics=%s (previous roadmaps preserved)",
        roadmap.id,
        user.id,
        subject,
        len(topics),
    )
    return roadmap


def generate_and_save_roadmap(
    db: Session,
    user: User,
    *,
    subject: str,
    class_grade: str,
    topics_text: str,
    exam_date: str | None = None,
    completion_time: str | None = None,
    current_level: str = "Intermediate",
    daily_hours: int = 2,
    learning_goals: str = "",
    pdf_text: str | None = None,
    roadmap_type: str = "manual",
) -> Roadmap:
    """Full pipeline: analyze (fast) → AI markdown → save."""
    logger.info(
        "Roadmap generation started user=%s subject=%s pdf=%s",
        user.id,
        subject,
        bool(pdf_text),
    )

    syllabus_analysis = build_syllabus_analysis_fast(
        pdf_text, subject, class_grade, topics_text
    )

    all_topics: list[str] = []
    topic_details: dict[str, dict] = {}
    for topic_data in syllabus_analysis.get("topics", []):
        if isinstance(topic_data, dict):
            name = (topic_data.get("name") or "").strip()
            if name:
                all_topics.append(name)
                topic_details[name] = topic_data
        elif isinstance(topic_data, str) and topic_data.strip():
            all_topics.append(topic_data.strip())

    for chapter in syllabus_analysis.get("chapters", []):
        for topic_name in chapter.get("topics", []):
            topic_name = str(topic_name).strip()
            if topic_name and topic_name not in all_topics:
                all_topics.append(topic_name)
                if topic_name not in topic_details:
                    topic_details[topic_name] = {
                        "name": topic_name,
                        "chapter": chapter.get("title", "General"),
                        "difficulty": chapter.get("difficulty", "medium"),
                        "estimated_hours": 3,
                    }

    performance_data = build_quiz_performance_data(
        db,
        user.id,
        user.full_name or user.username,
    )

    syllabus_data = {
        "student_name": user.full_name or user.username,
        "grade_class": class_grade,
        "subject": subject,
        "topics": ", ".join(all_topics),
        "exam_date": exam_date or "Not specified",
        "completion_time": completion_time or "Not specified",
        "current_level": current_level,
        "daily_hours": daily_hours,
        "learning_goals": learning_goals,
        "extra_context": (pdf_text or "")[:5000],
    }

    logger.info("Generating roadmap markdown via AI...")
    roadmap_markdown = generate_roadmap_with_ai(
        performance_data,
        syllabus_data,
        syllabus_analysis,
    )
    logger.info("Roadmap markdown ready (%s chars)", len(roadmap_markdown or ""))

    estimated_hours = syllabus_analysis.get("total_estimated_hours", len(all_topics) * 3)

    return create_roadmap_record(
        db,
        user,
        subject=subject,
        class_grade=class_grade,
        topics=all_topics,
        topic_details=topic_details,
        roadmap_markdown=roadmap_markdown,
        exam_date=exam_date,
        completion_time=completion_time,
        current_level=current_level,
        roadmap_type=roadmap_type,
        estimated_hours=estimated_hours,
    )


def serialize_roadmap_response(roadmap: Roadmap) -> dict[str, Any]:
    """JSON-serializable roadmap for API responses."""
    return {
        "id": roadmap.id,
        "subject": roadmap.subject,
        "title": roadmap.title,
        "class_grade": roadmap.class_grade,
        "exam_date": roadmap.exam_date,
        "completion_time": roadmap.completion_time,
        "current_level": roadmap.current_level,
        "estimated_hours": roadmap.estimated_hours,
        "total_topics": roadmap.total_topics,
        "completed_topics": roadmap.completed_topics,
        "progress_percentage": roadmap.progress_percentage,
        "roadmap_type": roadmap.roadmap_type,
        "roadmap": roadmap.markdown_content,
        "created_at": str(roadmap.created_at),
        "topics": [
            {
                "id": t.id,
                "name": t.topic_name,
                "description": t.description,
                "week": t.week_number,
                "day": t.day_number,
                "difficulty": t.difficulty_level,
                "estimated_hours": t.estimated_hours,
                "completed": t.is_completed,
                "progress": t.progress_percentage,
                "quiz_score": t.quiz_score,
                "quiz_attempts": t.quiz_attempts,
            }
            for t in roadmap.topics.order_by(RoadmapTopic.order_num)
        ],
    }


def list_roadmaps_summary(db: Session, user_id: int) -> list[dict[str, Any]]:
    """All non-archived roadmaps for history UI."""
    rows = (
        db.query(Roadmap)
        .filter(Roadmap.user_id == user_id, Roadmap.is_archived == False)
        .order_by(Roadmap.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "subject": r.subject,
            "title": r.title or r.subject,
            "class_grade": r.class_grade,
            "progress_percentage": r.progress_percentage,
            "total_topics": r.total_topics,
            "completed_topics": r.completed_topics,
            "is_active": r.is_active,
            "roadmap_type": r.roadmap_type,
            "exam_date": r.exam_date,
            "completion_time": r.completion_time,
            "created_at": str(r.created_at),
            "last_accessed": str(r.last_accessed_at),
            "status": _roadmap_status_label(r),
        }
        for r in rows
    ]


def _roadmap_status_label(roadmap: Roadmap) -> str:
    if roadmap.progress_percentage >= 100:
        return "completed"
    if roadmap.progress_percentage > 0:
        return "in_progress"
    return "not_started"
