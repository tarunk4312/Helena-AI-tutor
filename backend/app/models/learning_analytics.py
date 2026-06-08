"""Learning analytics models linking quiz, chat, and dashboard."""

from sqlalchemy import Column, Integer, String, DateTime, Float, Text, ForeignKey, Boolean, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base
from app.utils.time import utc_now


class ChatActivity(Base):
    """Tracks subjects and topics discussed with the AI chatbot."""
    __tablename__ = "chat_activities"
    __table_args__ = (
        UniqueConstraint("user_id", "subject", "topic", name="uq_chat_activity_user_subject_topic"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    subject = Column(String(100), nullable=False, default="General")
    topic = Column(String(200), nullable=False, default="General discussion")
    message_count = Column(Integer, default=0)
    first_asked_at = Column(DateTime, default=utc_now)
    last_asked_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    user = relationship("User", backref="chat_activities")


class SubjectAnalytics(Base):
    """Unified per-subject performance rollup for the dashboard."""
    __tablename__ = "subject_analytics"
    __table_args__ = (
        UniqueConstraint("user_id", "subject", name="uq_subject_analytics_user_subject"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    subject = Column(String(100), nullable=False)

    quiz_attempts = Column(Integer, default=0)
    quiz_avg_score = Column(Float, default=0.0)
    quiz_accuracy = Column(Float, default=0.0)
    chat_sessions = Column(Integer, default=0)
    chat_messages = Column(Integer, default=0)
    topics_completed = Column(Integer, default=0)
    learning_progress_pct = Column(Float, default=0.0)
    status = Column(String(20), default="neutral")  # weak, strong, neutral, improving
    trend = Column(String(20), default="stable")
    needs_improvement = Column(Boolean, default=False)
    last_activity_at = Column(DateTime, default=utc_now)

    user = relationship("User", backref="subject_analytics")


class UserLearningProgress(Base):
    """Cached snapshot of overall learning progress for fast dashboard loads."""
    __tablename__ = "user_learning_progress"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)

    subjects_studied = Column(Text, default="[]")
    topics_completed = Column(Integer, default=0)
    total_quizzes = Column(Integer, default=0)
    total_chat_messages = Column(Integer, default=0)
    total_conversations = Column(Integer, default=0)
    accuracy_rate = Column(Float, default=0.0)
    average_score = Column(Float, default=0.0)
    learning_progress_pct = Column(Float, default=0.0)
    weak_subjects = Column(Text, default="[]")
    strong_subjects = Column(Text, default="[]")
    recommended_topics = Column(Text, default="[]")
    frequent_chat_topics = Column(Text, default="[]")
    last_synced_at = Column(DateTime, default=utc_now)

    user = relationship("User", backref="learning_progress", uselist=False)
