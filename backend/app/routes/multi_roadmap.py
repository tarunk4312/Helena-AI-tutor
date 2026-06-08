"""Optimized Multi-Roadmap API with caching and performance optimization."""

import json
import logging
from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func, and_

from app.database import get_db
from app.middleware.auth_middleware import get_current_user
from app.models.user import User
from app.models.roadmap import Roadmap, RoadmapTopic
from app.services.cache_service import (
    cache_roadmap, get_cached_roadmap, invalidate_roadmap,
    cache_result, get_cache_key, set_cache, get_cache
)
from app.utils.time import utc_now

logger = logging.getLogger("ai-tutor")
router = APIRouter(prefix="/api/roadmaps", tags=["Multi-Roadmap"])


# ─── Request/Response Models ────────────────────────────────────────────────

class RoadmapCreate(BaseModel):
    subject: str = Field(..., max_length=100)
    title: Optional[str] = Field(None, max_length=200)
    class_grade: Optional[str] = None
    exam_date: Optional[str] = None
    completion_time: Optional[str] = None
    current_level: str = "Intermediate"
    topics: Optional[List[str]] = []
    priority: int = Field(2, ge=1, le=3)
    roadmap_type: str = "general"


class RoadmapUpdate(BaseModel):
    title: Optional[str] = None
    is_active: Optional[bool] = None
    priority: Optional[int] = None
    progress_percentage: Optional[float] = None


class TopicUpdate(BaseModel):
    is_completed: Optional[bool] = None
    progress_percentage: Optional[float] = None
    time_spent_minutes: Optional[int] = None


# ─── List Roadmaps (Optimized with Pagination) ──────────────────────────────

@router.get("")
def list_roadmaps(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    active_only: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    List user's roadmaps with pagination and caching.
    Returns lightweight data without full content.
    """
    # Check cache
    cache_key = get_cache_key("roadmap_list", current_user.id, page, limit, active_only)
    cached = get_cache(cache_key)
    if cached:
        return cached
    
    # Build query
    query = db.query(Roadmap).filter(Roadmap.user_id == current_user.id)
    
    if active_only:
        query = query.filter(Roadmap.is_active == True, Roadmap.is_archived == False)
    
    # Get total count
    total = query.count()
    
    # Paginate
    offset = (page - 1) * limit
    roadmaps = query.order_by(
        Roadmap.priority.asc(),
        Roadmap.last_accessed_at.desc()
    ).offset(offset).limit(limit).all()
    
    # Build lightweight response
    result = {
        "roadmaps": [
            {
                "id": r.id,
                "subject": r.subject,
                "title": r.title or r.subject,
                "priority": r.priority,
                "progress_percentage": r.progress_percentage,
                "total_topics": r.total_topics,
                "completed_topics": r.completed_topics,
                "is_active": r.is_active,
                "roadmap_type": r.roadmap_type,
                "exam_date": r.exam_date,
                "last_accessed": str(r.last_accessed_at),
                "created_at": str(r.created_at),
            }
            for r in roadmaps
        ],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "pages": (total + limit - 1) // limit
        }
    }
    
    # Cache for 5 minutes
    set_cache(cache_key, result, 300)
    
    return result


# ─── Get Single Roadmap (Cached) ────────────────────────────────────────────

@router.get("/{roadmap_id}")
def get_roadmap(
    roadmap_id: int,
    include_topics: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get roadmap details with optional topic loading.
    Heavily cached to reduce database queries.
    """
    # Check cache
    cached = get_cached_roadmap(current_user.id, roadmap_id)
    if cached and include_topics:
        return cached
    
    # Fetch from database
    roadmap = db.query(Roadmap).filter(
        Roadmap.id == roadmap_id,
        Roadmap.user_id == current_user.id
    ).first()
    
    if not roadmap:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    
    # Update last accessed
    roadmap.last_accessed_at = utc_now()
    db.commit()
    
    # Build response
    result = {
        "id": roadmap.id,
        "subject": roadmap.subject,
        "title": roadmap.title or roadmap.subject,
        "class_grade": roadmap.class_grade,
        "exam_date": roadmap.exam_date,
        "completion_time": roadmap.completion_time,
        "current_level": roadmap.current_level,
        "markdown_content": roadmap.markdown_content,
        "is_active": roadmap.is_active,
        "priority": roadmap.priority,
        "roadmap_type": roadmap.roadmap_type,
        "progress_percentage": roadmap.progress_percentage,
        "total_topics": roadmap.total_topics,
        "completed_topics": roadmap.completed_topics,
        "estimated_hours": roadmap.estimated_hours,
        "hours_spent": roadmap.hours_spent,
        "created_at": str(roadmap.created_at),
        "updated_at": str(roadmap.updated_at),
    }
    
    # Include topics if requested
    if include_topics:
        topics = roadmap.topics.order_by(RoadmapTopic.order_num).all()
        result["topics"] = [
            {
                "id": t.id,
                "topic_name": t.topic_name,
                "description": t.description,
                "week_number": t.week_number,
                "day_number": t.day_number,
                "order_num": t.order_num,
                "estimated_hours": t.estimated_hours,
                "difficulty_level": t.difficulty_level,
                "topic_type": t.topic_type,
                "is_completed": t.is_completed,
                "progress_percentage": t.progress_percentage,
                "time_spent_minutes": t.time_spent_minutes,
                "quiz_score": t.quiz_score,
                "completed_at": str(t.completed_at) if t.completed_at else None,
            }
            for t in topics
        ]
    
    # Cache the result
    cache_roadmap(current_user.id, roadmap_id, result)
    
    return result


# ─── Create Roadmap ──────────────────────────────────────────────────────────

@router.post("")
def create_roadmap(
    data: RoadmapCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create new roadmap with AI-generated structure."""
    from app.services.ai_service import get_ai_response
    
    # Generate roadmap content with AI
    prompt = f"""Create a comprehensive learning roadmap for {data.subject}.

Level: {data.current_level}
Class/Grade: {data.class_grade or 'Not specified'}
Exam Date: {data.exam_date or 'Not specified'}
Completion Time: {data.completion_time or 'Flexible'}

Generate a structured roadmap with:
1. Week-wise breakdown
2. Day-wise tasks
3. Topic progression
4. Practice sessions
5. Revision periods
6. Mock tests

Format as markdown with clear sections."""
    
    try:
        markdown_content = get_ai_response(
            [{"role": "user", "content": prompt}],
            mode="roadmap"
        )
    except Exception as e:
        logger.error(f"AI roadmap generation failed: {e}")
        markdown_content = f"# {data.subject} Learning Roadmap\n\nRoadmap content will be generated."
    
    # Create roadmap
    roadmap = Roadmap(
        user_id=current_user.id,
        subject=data.subject,
        title=data.title or f"{data.subject} Roadmap",
        class_grade=data.class_grade,
        exam_date=data.exam_date,
        completion_time=data.completion_time,
        current_level=data.current_level,
        markdown_content=markdown_content,
        is_active=True,
        priority=data.priority,
        roadmap_type=data.roadmap_type,
        total_topics=len(data.topics) if data.topics else 0,
    )
    
    db.add(roadmap)
    db.flush()
    
    # Add topics if provided
    if data.topics:
        for idx, topic_name in enumerate(data.topics):
            topic = RoadmapTopic(
                roadmap_id=roadmap.id,
                topic_name=topic_name,
                order_num=idx,
                week_number=(idx // 5) + 1,  # 5 topics per week
                day_number=(idx % 5) + 1,
            )
            db.add(topic)
    
    db.commit()
    db.refresh(roadmap)
    
    # Invalidate cache
    cache_key = get_cache_key("roadmap_list", current_user.id)
    from app.services.cache_service import delete_cache
    delete_cache(cache_key)
    
    return {"id": roadmap.id, "message": "Roadmap created successfully"}


# ─── Update Roadmap ──────────────────────────────────────────────────────────

@router.patch("/{roadmap_id}")
def update_roadmap(
    roadmap_id: int,
    data: RoadmapUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update roadmap metadata."""
    roadmap = db.query(Roadmap).filter(
        Roadmap.id == roadmap_id,
        Roadmap.user_id == current_user.id
    ).first()
    
    if not roadmap:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    
    # Update fields
    if data.title is not None:
        roadmap.title = data.title
    if data.is_active is not None:
        roadmap.is_active = data.is_active
    if data.priority is not None:
        roadmap.priority = data.priority
    if data.progress_percentage is not None:
        roadmap.progress_percentage = data.progress_percentage
    
    roadmap.updated_at = utc_now()
    db.commit()
    
    # Invalidate cache
    invalidate_roadmap(current_user.id, roadmap_id)
    
    return {"message": "Roadmap updated successfully"}


# ─── Update Topic Status ─────────────────────────────────────────────────────

@router.patch("/{roadmap_id}/topics/{topic_id}")
def update_topic(
    roadmap_id: int,
    topic_id: int,
    data: TopicUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update topic progress and completion status."""
    # Verify roadmap ownership
    roadmap = db.query(Roadmap).filter(
        Roadmap.id == roadmap_id,
        Roadmap.user_id == current_user.id
    ).first()
    
    if not roadmap:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    
    # Get topic
    topic = db.query(RoadmapTopic).filter(
        RoadmapTopic.id == topic_id,
        RoadmapTopic.roadmap_id == roadmap_id
    ).first()
    
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    
    # Update topic
    if data.is_completed is not None:
        topic.is_completed = data.is_completed
        if data.is_completed:
            topic.completed_at = utc_now()
            topic.progress_percentage = 100.0
    
    if data.progress_percentage is not None:
        topic.progress_percentage = data.progress_percentage
    
    if data.time_spent_minutes is not None:
        topic.time_spent_minutes += data.time_spent_minutes
        roadmap.hours_spent = int((roadmap.hours_spent * 60 + data.time_spent_minutes) / 60)
    
    # Update roadmap progress
    total_topics = roadmap.topics.count()
    completed_topics = roadmap.topics.filter(RoadmapTopic.is_completed == True).count()
    
    roadmap.total_topics = total_topics
    roadmap.completed_topics = completed_topics
    roadmap.progress_percentage = (completed_topics / total_topics * 100) if total_topics > 0 else 0
    roadmap.updated_at = utc_now()
    
    db.commit()
    
    # Invalidate cache
    invalidate_roadmap(current_user.id, roadmap_id)
    
    return {"message": "Topic updated successfully", "roadmap_progress": roadmap.progress_percentage}


# ─── Delete/Archive Roadmap ──────────────────────────────────────────────────

@router.delete("/{roadmap_id}")
def delete_roadmap(
    roadmap_id: int,
    permanent: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Archive or permanently delete roadmap."""
    roadmap = db.query(Roadmap).filter(
        Roadmap.id == roadmap_id,
        Roadmap.user_id == current_user.id
    ).first()
    
    if not roadmap:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    
    if permanent:
        db.delete(roadmap)
        message = "Roadmap permanently deleted"
    else:
        roadmap.is_archived = True
        roadmap.is_active = False
        message = "Roadmap archived"
    
    db.commit()
    
    # Invalidate cache
    invalidate_roadmap(current_user.id, roadmap_id)
    
    return {"message": message}


# ─── Get Roadmap Statistics ──────────────────────────────────────────────────

@router.get("/{roadmap_id}/stats")
def get_roadmap_stats(
    roadmap_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get detailed statistics for a roadmap."""
    roadmap = db.query(Roadmap).filter(
        Roadmap.id == roadmap_id,
        Roadmap.user_id == current_user.id
    ).first()
    
    if not roadmap:
        raise HTTPException(status_code=404, detail="Roadmap not found")
    
    # Calculate statistics
    topics = roadmap.topics.all()
    
    stats = {
        "total_topics": len(topics),
        "completed_topics": sum(1 for t in topics if t.is_completed),
        "in_progress_topics": sum(1 for t in topics if 0 < t.progress_percentage < 100),
        "not_started_topics": sum(1 for t in topics if t.progress_percentage == 0),
        "total_estimated_hours": sum(t.estimated_hours for t in topics),
        "total_spent_hours": sum(t.time_spent_minutes for t in topics) / 60,
        "average_quiz_score": sum(t.quiz_score for t in topics if t.quiz_score) / len([t for t in topics if t.quiz_score]) if any(t.quiz_score for t in topics) else None,
        "difficulty_breakdown": {
            "easy": sum(1 for t in topics if t.difficulty_level == "easy"),
            "medium": sum(1 for t in topics if t.difficulty_level == "medium"),
            "hard": sum(1 for t in topics if t.difficulty_level == "hard"),
        },
        "topic_type_breakdown": {
            "learning": sum(1 for t in topics if t.topic_type == "learning"),
            "practice": sum(1 for t in topics if t.topic_type == "practice"),
            "revision": sum(1 for t in topics if t.topic_type == "revision"),
            "quiz": sum(1 for t in topics if t.topic_type == "quiz"),
        }
    }
    
    return stats
