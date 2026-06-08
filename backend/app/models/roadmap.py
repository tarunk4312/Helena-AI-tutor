from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Boolean, Float, Index
from sqlalchemy.orm import relationship
from app.database import Base
from app.utils.time import utc_now

class Roadmap(Base):
    __tablename__ = "roadmaps"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    subject = Column(String(100), nullable=False, index=True)
    title = Column(String(200), nullable=True)
    class_grade = Column(String(100), nullable=True)
    exam_date = Column(String(50), nullable=True)
    completion_time = Column(String(100), nullable=True)
    current_level = Column(String(50), default="Intermediate")
    markdown_content = Column(Text, nullable=False)
    
    # Multi-roadmap support
    is_active = Column(Boolean, default=True, index=True)
    is_archived = Column(Boolean, default=False)
    priority = Column(Integer, default=2)  # 1=high, 2=medium, 3=low
    roadmap_type = Column(String(50), default="general")  # general, exam_prep, skill_building
    
    # Progress tracking
    progress_percentage = Column(Float, default=0.0)
    total_topics = Column(Integer, default=0)
    completed_topics = Column(Integer, default=0)
    
    # Time tracking
    estimated_hours = Column(Integer, nullable=True)
    hours_spent = Column(Integer, default=0)
    
    # Week/Day structure (JSON stored as text for SQLite compatibility)
    schedule_json = Column(Text, nullable=True)  # Stores week/day breakdown
    
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)
    last_accessed_at = Column(DateTime, default=utc_now)

    user = relationship("User", back_populates="roadmaps")
    topics = relationship("RoadmapTopic", back_populates="roadmap", cascade="all, delete-orphan", lazy="dynamic")
    
    # Add composite index for common queries
    __table_args__ = (
        Index('idx_user_active', 'user_id', 'is_active'),
        Index('idx_user_subject', 'user_id', 'subject'),
    )

class RoadmapTopic(Base):
    __tablename__ = "roadmap_topics"

    id = Column(Integer, primary_key=True, index=True)
    roadmap_id = Column(Integer, ForeignKey("roadmaps.id"), nullable=False, index=True)
    topic_name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    
    # Timeline positioning
    week_number = Column(Integer, nullable=True)
    day_number = Column(Integer, nullable=True)
    order_num = Column(Integer, default=0)
    
    # Time and difficulty
    estimated_hours = Column(Integer, default=3)
    difficulty_level = Column(String(20), default="medium")  # easy, medium, hard
    topic_type = Column(String(50), default="learning")  # learning, practice, revision, quiz
    
    # Progress tracking
    is_completed = Column(Boolean, default=False, index=True)
    completed_at = Column(DateTime, nullable=True)
    progress_percentage = Column(Float, default=0.0)
    time_spent_minutes = Column(Integer, default=0)
    
    # Quiz performance
    quiz_score = Column(Float, nullable=True)
    quiz_attempts = Column(Integer, default=0)
    
    # Resources (JSON as text)
    resources_json = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    roadmap = relationship("Roadmap", back_populates="topics")
    
    __table_args__ = (
        Index('idx_roadmap_completed', 'roadmap_id', 'is_completed'),
        Index('idx_roadmap_week', 'roadmap_id', 'week_number'),
    )
