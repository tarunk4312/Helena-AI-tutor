"""Shared quiz performance aggregation for dashboard and roadmaps."""
from sqlalchemy.orm import Session

from app.models.quiz import QuizAttempt


def build_quiz_performance_data(db: Session, user_id: int, student_name: str) -> dict:
    quiz_attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id, QuizAttempt.completed == True)
        .all()
    )

    subjects_data: dict[str, dict] = {}
    for attempt in quiz_attempts:
        subj = attempt.quiz.subject if attempt.quiz else "General"
        if subj not in subjects_data:
            subjects_data[subj] = {"total_score": 0.0, "count": 0}
        subjects_data[subj]["total_score"] += attempt.score
        subjects_data[subj]["count"] += 1

    return {
        "student_name": student_name,
        "subjects": [
            {
                "subject": subj,
                "average_score": round(data["total_score"] / data["count"], 1),
                "quizzes_taken": data["count"],
            }
            for subj, data in subjects_data.items()
        ],
    }


def score_trend(scores: list[float]) -> str:
    """Scores ordered newest-first (most recent at index 0)."""
    if len(scores) < 2:
        return "stable"
    recent, previous = scores[0], scores[1]
    if recent > previous + 2:
        return "improving"
    if recent < previous - 2:
        return "declining"
    return "stable"
