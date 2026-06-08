"""Student Intelligence Models - Helena's memory and learning analytics system."""

from sqlalchemy import (
    Column, Integer, String, DateTime, Text, ForeignKey, Float, Boolean, JSON
)
from sqlalchemy.orm import relationship
from app.database import Base
from app.utils.time import utc_now


class StudentProfile(Base):
    """Centralized student intelligence profile - Helena's brain for each student."""
    __tablename__ = "student_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)

    # Learning metrics
    total_study_time_minutes = Column(Integer, default=0)
    study_streak_days = Column(Integer, default=0)
    last_study_date = Column(DateTime, nullable=True)
    total_sessions = Column(Integer, default=0)

    # Performance summary (JSON)
    weak_topics = Column(Text, default="[]")       # JSON list
    strong_topics = Column(Text, default="[]")     # JSON list
    mastered_topics = Column(Text, default="[]")   # JSON list
    recommended_topics = Column(Text, default="[]") # JSON list

    # Learning style detected by Helena
    learning_style = Column(String(50), default="balanced")  # visual, reading, practice, balanced
    difficulty_preference = Column(String(20), default="medium")  # easy, medium, hard
    avg_session_length_minutes = Column(Float, default=0.0)

    # Motivation & engagement
    motivation_level = Column(String(20), default="medium")  # low, medium, high
    engagement_score = Column(Float, default=50.0)  # 0-100
    last_helena_message = Column(Text, nullable=True)  # Last motivational message from Helena

    # AI-generated insights (JSON)
    ai_insights = Column(Text, default="{}")
    improvement_areas = Column(Text, default="[]")
    achievement_badges = Column(Text, default="[]")

    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    user = relationship("User", backref="student_profile", uselist=False)
    topic_performances = relationship("TopicPerformance", back_populates="profile", cascade="all, delete-orphan")
    study_sessions = relationship("StudySession", back_populates="profile", cascade="all, delete-orphan")
    achievements = relationship("Achievement", back_populates="profile", cascade="all, delete-orphan")


class TopicPerformance(Base):
    """Tracks performance per topic across all activities."""
    __tablename__ = "topic_performances"

    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("student_profiles.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    topic = Column(String(200), nullable=False)
    subject = Column(String(100), nullable=True)

    # Quiz performance
    quiz_attempts = Column(Integer, default=0)
    quiz_avg_score = Column(Float, default=0.0)
    quiz_best_score = Column(Float, default=0.0)
    quiz_last_score = Column(Float, nullable=True)

    # Chat engagement
    chat_questions_asked = Column(Integer, default=0)
    last_asked_at = Column(DateTime, nullable=True)

    # Mastery level: 0=unknown, 1=struggling, 2=learning, 3=proficient, 4=mastered
    mastery_level = Column(Integer, default=0)
    mastery_label = Column(String(20), default="unknown")

    # Trend: improving, declining, stable
    trend = Column(String(20), default="stable")

    # Revision needed flag
    needs_revision = Column(Boolean, default=False)
    revision_priority = Column(Integer, default=0)  # 0=none, 1=low, 2=medium, 3=high

    times_revised = Column(Integer, default=0)
    first_seen_at = Column(DateTime, default=utc_now)
    last_updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    profile = relationship("StudentProfile", back_populates="topic_performances")


class StudySession(Base):
    """Tracks individual study sessions for pattern analysis."""
    __tablename__ = "study_sessions"

    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("student_profiles.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    session_type = Column(String(30), nullable=False)  # chat, quiz, roadmap, pdf_analysis
    subject = Column(String(100), nullable=True)
    topic = Column(String(200), nullable=True)
    duration_minutes = Column(Integer, default=0)

    # Performance in this session
    score = Column(Float, nullable=True)
    questions_answered = Column(Integer, default=0)
    correct_answers = Column(Integer, default=0)

    # Helena's assessment of this session
    helena_assessment = Column(Text, nullable=True)
    mood_detected = Column(String(30), default="neutral")  # frustrated, engaged, neutral, confident

    started_at = Column(DateTime, default=utc_now)
    ended_at = Column(DateTime, nullable=True)

    profile = relationship("StudentProfile", back_populates="study_sessions")


class Achievement(Base):
    """Student achievements and badges awarded by Helena."""
    __tablename__ = "achievements"

    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(Integer, ForeignKey("student_profiles.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    badge_id = Column(String(50), nullable=False)
    badge_name = Column(String(100), nullable=False)
    badge_description = Column(Text, nullable=True)
    badge_icon = Column(String(50), default="fa-trophy")
    badge_color = Column(String(20), default="#f59e0b")

    earned_at = Column(DateTime, default=utc_now)
    context = Column(Text, nullable=True)  # What triggered this achievement

    profile = relationship("StudentProfile", back_populates="achievements")


class LearningRecommendation(Base):
    """AI-generated learning recommendations for each student."""
    __tablename__ = "learning_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    recommendation_type = Column(String(50), nullable=False)  # topic_review, quiz, roadmap, chat
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    subject = Column(String(100), nullable=True)
    topic = Column(String(200), nullable=True)
    priority = Column(Integer, default=1)  # 1=low, 2=medium, 3=high, 4=urgent

    # Action data (JSON) - what to do when clicked
    action_data = Column(Text, default="{}")

    is_completed = Column(Boolean, default=False)
    is_dismissed = Column(Boolean, default=False)

    created_at = Column(DateTime, default=utc_now)
    expires_at = Column(DateTime, nullable=True)

    user = relationship("User", backref="recommendations")


class PDFDocument(Base):
    """Tracks uploaded PDFs and their analysis by Helena."""
    __tablename__ = "pdf_documents"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)

    filename = Column(String(255), nullable=False)
    subject = Column(String(100), nullable=True)
    extracted_topics = Column(Text, default="[]")  # JSON list of topics found
    summary = Column(Text, nullable=True)
    quiz_generated = Column(Boolean, default=False)
    roadmap_generated = Column(Boolean, default=False)

    # Helena's analysis
    helena_analysis = Column(Text, nullable=True)
    difficulty_level = Column(String(20), default="medium")

    uploaded_at = Column(DateTime, default=utc_now)
    analyzed_at = Column(DateTime, nullable=True)

    user = relationship("User", backref="pdf_documents")
