"""Advanced Multi-Roadmap System with AI Scheduling and Reminders."""

from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Float
from sqlalchemy.orm import relationship
from app.database import Base
from app.utils.time import utc_now


class StudyTimetable(Base):
    """AI-generated daily/weekly study timetable."""
    __tablename__ = "study_timetables"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Timetable metadata
    timetable_type = Column(String(20), default="daily")  # daily, weekly, monthly
    target_date = Column(DateTime, nullable=False)  # Which day/week this is for
    
    # Schedule data (JSON)
    schedule_data = Column(Text, nullable=False)  # JSON: time slots, subjects, tasks
    
    # Status
    is_active = Column(Boolean, default=True)
    completion_percentage = Column(Float, default=0.0)
    
    # AI optimization
    ai_generated = Column(Boolean, default=True)
    optimization_score = Column(Float, nullable=True)  # How well-balanced the schedule is
    
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    # Relationship
    user = relationship("User")


class StudyReminder(Base):
    """Smart AI reminders for students."""
    __tablename__ = "study_reminders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    roadmap_id = Column(Integer, ForeignKey("roadmaps.id"), nullable=True)
    
    # Reminder details
    reminder_type = Column(String(50), nullable=False)  # study_time, pending_topic, revision, quiz, weak_subject
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    
    # Scheduling
    scheduled_time = Column(DateTime, nullable=False)
    is_sent = Column(Boolean, default=False)
    sent_at = Column(DateTime, nullable=True)
    
    # Priority
    priority = Column(Integer, default=2)  # 1=high, 2=medium, 3=low
    
    # Action data
    action_type = Column(String(50), nullable=True)  # open_roadmap, take_quiz, review_topic
    action_data = Column(Text, nullable=True)  # JSON: additional action parameters
    
    # Status
    is_dismissed = Column(Boolean, default=False)
    is_completed = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=utc_now)

    # Relationships
    user = relationship("User")
    roadmap = relationship("Roadmap")


class RoadmapWeek(Base):
    """Week-wise breakdown of roadmap."""
    __tablename__ = "roadmap_weeks"

    id = Column(Integer, primary_key=True, index=True)
    roadmap_id = Column(Integer, ForeignKey("roadmaps.id"), nullable=False)
    
    week_number = Column(Integer, nullable=False)
    week_title = Column(String(200), nullable=False)
    week_description = Column(Text, nullable=True)
    
    # Goals
    learning_goals = Column(Text, nullable=True)  # JSON: list of goals
    estimated_hours = Column(Float, default=10.0)
    
    # Progress
    is_completed = Column(Boolean, default=False)
    completion_percentage = Column(Float, default=0.0)
    actual_hours_spent = Column(Float, default=0.0)
    
    # Dates
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, default=utc_now)

    # Relationships
    roadmap = relationship("Roadmap")
    days = relationship("RoadmapDay", back_populates="week", cascade="all, delete-orphan")


class RoadmapDay(Base):
    """Day-wise breakdown of roadmap."""
    __tablename__ = "roadmap_days"

    id = Column(Integer, primary_key=True, index=True)
    week_id = Column(Integer, ForeignKey("roadmap_weeks.id"), nullable=False)
    roadmap_id = Column(Integer, ForeignKey("roadmaps.id"), nullable=False)
    
    day_number = Column(Integer, nullable=False)  # Day within the week (1-7)
    day_title = Column(String(200), nullable=False)
    day_description = Column(Text, nullable=True)
    
    # Tasks
    tasks_data = Column(Text, nullable=False)  # JSON: list of tasks for the day
    
    # Progress
    is_completed = Column(Boolean, default=False)
    completion_percentage = Column(Float, default=0.0)
    actual_hours_spent = Column(Float, default=0.0)
    
    # Date
    target_date = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, default=utc_now)

    # Relationships
    week = relationship("RoadmapWeek", back_populates="days")
    roadmap = relationship("Roadmap")


class RoadmapMilestone(Base):
    """Major milestones in learning roadmap."""
    __tablename__ = "roadmap_milestones"

    id = Column(Integer, primary_key=True, index=True)
    roadmap_id = Column(Integer, ForeignKey("roadmaps.id"), nullable=False)
    
    milestone_name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    milestone_type = Column(String(50), default="checkpoint")  # checkpoint, exam, project, assessment
    
    # Scheduling
    target_date = Column(DateTime, nullable=True)
    order_index = Column(Integer, default=0)
    
    # Status
    is_completed = Column(Boolean, default=False)
    completed_at = Column(DateTime, nullable=True)
    
    # Requirements
    required_topics = Column(Text, nullable=True)  # JSON: list of topic IDs
    
    created_at = Column(DateTime, default=utc_now)

    # Relationship
    roadmap = relationship("Roadmap")


class PendingTask(Base):
    """Track pending tasks across all roadmaps."""
    __tablename__ = "pending_tasks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    roadmap_id = Column(Integer, ForeignKey("roadmaps.id"), nullable=False)
    
    task_type = Column(String(50), nullable=False)  # topic, quiz, revision, practice
    task_title = Column(String(200), nullable=False)
    task_description = Column(Text, nullable=True)
    
    # Priority
    priority = Column(Integer, default=2)  # 1=high, 2=medium, 3=low
    due_date = Column(DateTime, nullable=True)
    
    # Status
    is_completed = Column(Boolean, default=False)
    completed_at = Column(DateTime, nullable=True)
    
    # Tracking
    reminder_sent = Column(Boolean, default=False)
    overdue = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=utc_now)

    # Relationships
    user = relationship("User")
    roadmap = relationship("Roadmap")
