"""AI-Powered Study Timetable Generation Engine."""

import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional

from sqlalchemy.orm import Session

from app.models.user import User
from app.models.roadmap import Roadmap, RoadmapTopic
from app.models.advanced_roadmap import StudyTimetable, StudyReminder, PendingTask
from app.models.student_intelligence import StudentProfile, TopicPerformance
from app.utils.time import utc_now

logger = logging.getLogger("ai-tutor")


def generate_daily_timetable(db: Session, user_id: int, target_date: datetime) -> Dict:
    """
    Generate AI-optimized daily study timetable.
    
    Analyzes:
    - Active roadmaps
    - Weak subjects
    - Pending tasks
    - Study patterns
    - Available time
    
    Returns balanced daily schedule.
    """
    # Get user's active roadmaps
    roadmaps = db.query(Roadmap).filter(
        Roadmap.user_id == user_id,
        Roadmap.is_active == True
    ).all()
    
    if not roadmaps:
        return {"error": "No active roadmaps found"}
    
    # Get student intelligence
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    
    # Get weak topics
    weak_topics = []
    if profile:
        try:
            weak_topics = json.loads(profile.weak_topics or "[]")
        except:
            weak_topics = []
    
    # Get pending tasks
    pending = db.query(PendingTask).filter(
        PendingTask.user_id == user_id,
        PendingTask.is_completed == False
    ).order_by(PendingTask.priority).limit(10).all()
    
    # Build schedule
    schedule = {
        "date": target_date.strftime("%Y-%m-%d"),
        "day_of_week": target_date.strftime("%A"),
        "time_slots": [],
        "total_study_hours": 0,
        "subjects_covered": [],
        "priority_tasks": []
    }
    
    # Define time slots (customizable)
    time_slots = [
        {"start": "06:00", "end": "07:00", "type": "morning_revision"},
        {"start": "09:00", "end": "11:00", "type": "deep_learning"},
        {"start": "11:15", "end": "12:15", "type": "practice"},
        {"start": "14:00", "end": "16:00", "type": "deep_learning"},
        {"start": "16:15", "end": "17:15", "type": "revision"},
        {"start": "19:00", "end": "20:30", "type": "practice_quiz"},
        {"start": "20:45", "end": "21:30", "type": "light_review"}
    ]
    
    # Allocate subjects to time slots
    roadmap_index = 0
    weak_topic_index = 0
    
    for slot in time_slots:
        slot_data = {
            "start_time": slot["start"],
            "end_time": slot["end"],
            "duration_minutes": calculate_duration(slot["start"], slot["end"]),
            "slot_type": slot["type"],
            "subject": None,
            "topic": None,
            "activity": None,
            "roadmap_id": None
        }
        
        # Prioritize weak topics in deep learning slots
        if slot["type"] == "deep_learning" and weak_topics:
            topic = weak_topics[weak_topic_index % len(weak_topics)]
            slot_data["subject"] = topic
            slot_data["topic"] = f"Focus on {topic}"
            slot_data["activity"] = "Learn concepts, watch explanations, take notes"
            weak_topic_index += 1
        
        # Allocate roadmap topics
        elif roadmaps:
            roadmap = roadmaps[roadmap_index % len(roadmaps)]
            slot_data["subject"] = roadmap.subject
            slot_data["roadmap_id"] = roadmap.id
            
            # Get next incomplete topic
            next_topic = db.query(RoadmapTopic).filter(
                RoadmapTopic.roadmap_id == roadmap.id,
                RoadmapTopic.is_completed == False
            ).order_by(RoadmapTopic.order_num).first()
            
            if next_topic:
                slot_data["topic"] = next_topic.topic_name
                
                if slot["type"] == "practice" or slot["type"] == "practice_quiz":
                    slot_data["activity"] = "Practice problems and take quiz"
                elif slot["type"] == "revision":
                    slot_data["activity"] = "Review and revise concepts"
                else:
                    slot_data["activity"] = "Learn new concepts"
            
            roadmap_index += 1
        
        schedule["time_slots"].append(slot_data)
        schedule["total_study_hours"] += slot_data["duration_minutes"] / 60
    
    # Add subjects covered
    schedule["subjects_covered"] = list(set([
        slot["subject"] for slot in schedule["time_slots"] if slot["subject"]
    ]))
    
    # Add priority tasks
    schedule["priority_tasks"] = [
        {
            "id": task.id,
            "title": task.task_title,
            "roadmap": db.query(Roadmap).get(task.roadmap_id).subject if task.roadmap_id else "General",
            "priority": task.priority,
            "due_date": task.due_date.strftime("%Y-%m-%d") if task.due_date else None
        }
        for task in pending[:5]
    ]
    
    # Save timetable to database
    timetable = StudyTimetable(
        user_id=user_id,
        timetable_type="daily",
        target_date=target_date,
        schedule_data=json.dumps(schedule),
        is_active=True,
        ai_generated=True,
        optimization_score=calculate_optimization_score(schedule)
    )
    db.add(timetable)
    db.commit()
    
    return schedule


def generate_weekly_timetable(db: Session, user_id: int, start_date: datetime) -> Dict:
    """Generate AI-optimized weekly study timetable."""
    weekly_schedule = {
        "week_start": start_date.strftime("%Y-%m-%d"),
        "week_end": (start_date + timedelta(days=6)).strftime("%Y-%m-%d"),
        "days": []
    }
    
    for day_offset in range(7):
        target_date = start_date + timedelta(days=day_offset)
        daily_schedule = generate_daily_timetable(db, user_id, target_date)
        weekly_schedule["days"].append(daily_schedule)
    
    return weekly_schedule


def generate_smart_reminders(db: Session, user_id: int) -> List[Dict]:
    """
    Generate intelligent AI reminders based on:
    - Pending tasks
    - Weak subjects
    - Missed schedules
    - Roadmap progress
    - Study patterns
    """
    reminders = []
    
    # Get active roadmaps
    roadmaps = db.query(Roadmap).filter(
        Roadmap.user_id == user_id,
        Roadmap.is_active == True
    ).all()
    
    # Get student profile
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user_id).first()
    
    # Get pending tasks
    pending_tasks = db.query(PendingTask).filter(
        PendingTask.user_id == user_id,
        PendingTask.is_completed == False
    ).all()
    
    # Reminder 1: Study time reminder
    now = utc_now()
    current_hour = now.hour
    
    if 9 <= current_hour < 10:
        reminders.append({
            "type": "study_time",
            "title": "Time to Study!",
            "message": "Good morning! It's time to start your learning session. Helena has prepared your study plan for today.",
            "priority": 1,
            "scheduled_time": now,
            "action_type": "open_timetable"
        })
    
    # Reminder 2: Pending topics
    if len(pending_tasks) > 0:
        pending_count = len(pending_tasks)
        subjects = list(set([
            db.query(Roadmap).get(task.roadmap_id).subject 
            for task in pending_tasks if task.roadmap_id
        ]))
        
        reminders.append({
            "type": "pending_topic",
            "title": f"{pending_count} Pending Tasks",
            "message": f"You have {pending_count} pending tasks in {', '.join(subjects[:2])}. Let's complete them today!",
            "priority": 2,
            "scheduled_time": now,
            "action_type": "view_pending"
        })
    
    # Reminder 3: Weak subjects
    if profile:
        try:
            weak_topics = json.loads(profile.weak_topics or "[]")
            if weak_topics:
                reminders.append({
                    "type": "weak_subject",
                    "title": "Focus on Weak Topics",
                    "message": f"Helena recommends practicing {weak_topics[0]} today. Your performance here needs improvement.",
                    "priority": 1,
                    "scheduled_time": now,
                    "action_type": "practice_topic",
                    "action_data": json.dumps({"topic": weak_topics[0]})
                })
        except:
            pass
    
    # Reminder 4: Roadmap progress
    for roadmap in roadmaps:
        total_topics = len(roadmap.topics)
        completed_topics = sum(1 for t in roadmap.topics if t.is_completed)
        
        if total_topics > 0:
            progress = (completed_topics / total_topics) * 100
            
            if progress < 30:
                reminders.append({
                    "type": "roadmap_progress",
                    "title": f"{roadmap.subject} Roadmap Needs Attention",
                    "message": f"Your {roadmap.subject} roadmap progress is at {progress:.0f}%. Let's pick up the pace!",
                    "priority": 2,
                    "scheduled_time": now,
                    "action_type": "open_roadmap",
                    "action_data": json.dumps({"roadmap_id": roadmap.id})
                })
    
    # Reminder 5: Revision reminder
    if profile and profile.study_streak_days > 0:
        reminders.append({
            "type": "revision",
            "title": "Time for Revision",
            "message": f"Great {profile.study_streak_days}-day streak! Let's revise what you learned this week to strengthen your memory.",
            "priority": 2,
            "scheduled_time": now,
            "action_type": "start_revision"
        })
    
    # Save reminders to database
    for reminder_data in reminders:
        reminder = StudyReminder(
            user_id=user_id,
            reminder_type=reminder_data["type"],
            title=reminder_data["title"],
            message=reminder_data["message"],
            scheduled_time=reminder_data["scheduled_time"],
            priority=reminder_data["priority"],
            action_type=reminder_data.get("action_type"),
            action_data=reminder_data.get("action_data"),
            is_sent=False
        )
        db.add(reminder)
    
    db.commit()
    
    return reminders


def calculate_duration(start_time: str, end_time: str) -> int:
    """Calculate duration in minutes between two time strings."""
    start_h, start_m = map(int, start_time.split(":"))
    end_h, end_m = map(int, end_time.split(":"))
    
    start_minutes = start_h * 60 + start_m
    end_minutes = end_h * 60 + end_m
    
    return end_minutes - start_minutes


def calculate_optimization_score(schedule: Dict) -> float:
    """Calculate how well-balanced and optimized the schedule is."""
    score = 100.0
    
    # Check if subjects are balanced
    subjects = [slot["subject"] for slot in schedule["time_slots"] if slot["subject"]]
    if subjects:
        subject_counts = {}
        for subj in subjects:
            subject_counts[subj] = subject_counts.get(subj, 0) + 1
        
        # Penalize if one subject dominates
        max_count = max(subject_counts.values())
        if max_count > len(subjects) * 0.6:
            score -= 20
    
    # Check total study hours (optimal: 4-6 hours)
    total_hours = schedule["total_study_hours"]
    if total_hours < 3:
        score -= 15
    elif total_hours > 8:
        score -= 10
    
    # Bonus for covering multiple subjects
    unique_subjects = len(set(subjects))
    if unique_subjects >= 3:
        score += 10
    
    return max(0, min(100, score))


def update_pending_tasks(db: Session, user_id: int):
    """Update pending tasks based on roadmap progress."""
    roadmaps = db.query(Roadmap).filter(
        Roadmap.user_id == user_id,
        Roadmap.is_active == True
    ).all()
    
    for roadmap in roadmaps:
        # Get incomplete topics
        incomplete_topics = db.query(RoadmapTopic).filter(
            RoadmapTopic.roadmap_id == roadmap.id,
            RoadmapTopic.is_completed == False
        ).all()
        
        for topic in incomplete_topics:
            # Check if task already exists
            existing = db.query(PendingTask).filter(
                PendingTask.user_id == user_id,
                PendingTask.roadmap_id == roadmap.id,
                PendingTask.task_title == topic.topic_name,
                PendingTask.is_completed == False
            ).first()
            
            if not existing:
                # Create new pending task
                task = PendingTask(
                    user_id=user_id,
                    roadmap_id=roadmap.id,
                    task_type="topic",
                    task_title=topic.topic_name,
                    task_description=f"Complete {topic.topic_name} from {roadmap.subject} roadmap",
                    priority=2,
                    is_completed=False
                )
                db.add(task)
    
    db.commit()
