import logging
from sqlalchemy.orm import Session

logger = logging.getLogger("ai-tutor")
from app.models.quiz import Quiz, QuizQuestion, QuizAttempt, QuizAnswer
from app.services.ai_service import (
    generate_quiz_with_ai,
    get_fallback_quiz,
    generate_quiz_completion_feedback,
)
from app.utils.quiz_validators import filter_academic_questions
from app.utils.time import utc_now


VALID_DIFFICULTIES = {"easy", "medium", "hard", "expert", "adaptive"}
DIFFICULTY_ORDER = ["easy", "medium", "hard", "expert"]


def _resolve_adaptive_difficulty(db: Session, user_id: int, subject: str | None, topic: str) -> tuple[str, list[str]]:
    """Pick starting difficulty and weak topics for adaptive mode."""
    from app.models.student_intelligence import TopicPerformance

    subject_query = subject or topic
    subject_performances = db.query(TopicPerformance).filter(
        TopicPerformance.user_id == user_id,
        TopicPerformance.subject.ilike(f"%{subject_query}%"),
    ).all()

    if not subject_performances:
        resolved = "medium"
    else:
        total_scores = [tp.quiz_avg_score for tp in subject_performances if tp.quiz_attempts > 0]
        avg_score = sum(total_scores) / len(total_scores) if total_scores else 70.0
        if avg_score >= 80:
            resolved = "hard"
        elif avg_score < 50:
            resolved = "easy"
        else:
            resolved = "medium"

    weak_performances = db.query(TopicPerformance).filter(
        TopicPerformance.user_id == user_id,
        TopicPerformance.subject.ilike(f"%{subject_query}%"),
        TopicPerformance.mastery_level <= 2,
    ).all()
    weak_areas = [tp.topic for tp in weak_performances if tp.topic]
    return resolved, weak_areas


def _assign_subtopic_tags(questions: list[dict], extracted_topics: list[str] | None) -> list[dict]:
    """Distribute subtopic tags evenly across questions for PDF coverage."""
    if not extracted_topics:
        return questions
    topics = [t for t in extracted_topics if t]
    if not topics:
        return questions
    for idx, q in enumerate(questions):
        q["subtopic_tag"] = topics[idx % len(topics)]
    return questions


def create_quiz_from_ai(
    db: Session,
    topic: str,
    num_questions: int = 5,
    difficulty: str = "medium",
    user_id: int = None,
    context_text: str = None,
    extracted_topics: list[str] | None = None,
    subject: str | None = None,
    class_grade: str | None = None,
    quiz_type: str = "mcq",
) -> Quiz:
    """Generate and save a quiz with adaptive AI options."""
    num_questions = max(1, min(int(num_questions or 5), 30))
    if difficulty not in VALID_DIFFICULTIES:
        difficulty = "medium"

    resolved_difficulty = difficulty
    adaptive_weak_areas: list[str] = []

    if difficulty == "adaptive" and user_id:
        resolved_difficulty, adaptive_weak_areas = _resolve_adaptive_difficulty(
            db, user_id, subject, topic
        )
    elif difficulty == "expert":
        resolved_difficulty = "expert"

    generation_topic = topic
    if adaptive_weak_areas:
        weak_str = ", ".join(adaptive_weak_areas[:3])
        generation_topic = f"{topic} (prioritize weak areas: {weak_str})"

    quiz_data = generate_quiz_with_ai(
        topic=generation_topic,
        num_questions=num_questions,
        difficulty=resolved_difficulty,
        context_text=context_text,
        extracted_topics=extracted_topics,
        subject=subject,
        class_grade=class_grade,
        quiz_type=quiz_type,
    )

    fallback_questions = get_fallback_quiz(
        topic, num_questions, resolved_difficulty, extracted_topics, quiz_type
    ).get("questions", [])

    raw_questions = []
    for question_data in quiz_data.get("questions", []):
        if isinstance(question_data, dict) and "question_text" in question_data:
            raw_questions.append(question_data)

    questions = filter_academic_questions(raw_questions)
    if len(questions) < num_questions:
        extra = filter_academic_questions(fallback_questions)
        questions.extend(extra[len(questions):num_questions])

    questions = _assign_subtopic_tags(questions[:num_questions], extracted_topics)

    clean_topic = topic.replace("PDF: ", "").strip() if topic else subject or "General"

    quiz = Quiz(
        user_id=user_id,
        title=quiz_data.get("title", f"Quiz: {clean_topic}"),
        subject=subject or topic,
        topic=clean_topic,
        difficulty=difficulty,
        class_grade=class_grade,
        quiz_type=quiz_type,
        description=quiz_data.get(
            "description",
            f"A personalized {quiz_type} quiz covering {clean_topic}.",
        ),
    )
    if not questions:
        raise ValueError("No quiz questions could be generated. Please retry.")

    db.add(quiz)
    db.flush()

    for idx, q in enumerate(questions[:num_questions]):
        q_type = q.get("question_type", "mcq")
        question = QuizQuestion(
            quiz_id=quiz.id,
            question_text=q["question_text"],
            option_a=q.get("option_a", ""),
            option_b=q.get("option_b", ""),
            option_c=q.get("option_c", ""),
            option_d=q.get("option_d", ""),
            correct_answer=q.get("correct_answer", "").upper() if q.get("correct_answer") else "",
            ideal_answer=q.get("ideal_answer", ""),
            question_type=q_type,
            difficulty_tag=q.get("difficulty_tag", resolved_difficulty),
            subtopic_tag=q.get("subtopic_tag"),
            explanation=q.get("explanation", ""),
            order_num=idx,
        )
        db.add(question)

    db.commit()
    db.refresh(quiz)
    logger.info(
        "Quiz saved id=%s title=%s questions=%s",
        quiz.id,
        quiz.title,
        len(quiz.questions),
    )
    return quiz


def start_quiz_attempt(db: Session, user_id: int, quiz_id: int) -> QuizAttempt:
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id).first()
    if not quiz:
        return None
    if quiz.user_id is not None and quiz.user_id != user_id:
        return None

    session_difficulty = "medium"
    if quiz.difficulty == "adaptive":
        if quiz.user_id:
            session_difficulty, _ = _resolve_adaptive_difficulty(
                db, quiz.user_id, quiz.subject, quiz.topic or quiz.subject
            )
        else:
            session_difficulty = "medium"

    attempt = QuizAttempt(
        user_id=user_id,
        quiz_id=quiz_id,
        total_questions=len(quiz.questions),
        session_difficulty=session_difficulty,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt


def _adjust_session_difficulty(attempt: QuizAttempt, is_correct: bool) -> str:
    """In-session adaptive: raise/lower difficulty based on streaks."""
    current = attempt.session_difficulty or "medium"
    idx = DIFFICULTY_ORDER.index(current) if current in DIFFICULTY_ORDER else 1

    if is_correct:
        attempt.consecutive_correct = (attempt.consecutive_correct or 0) + 1
        attempt.consecutive_wrong = 0
        if attempt.consecutive_correct >= 2 and idx < len(DIFFICULTY_ORDER) - 1:
            idx += 1
            attempt.consecutive_correct = 0
    else:
        attempt.consecutive_wrong = (attempt.consecutive_wrong or 0) + 1
        attempt.consecutive_correct = 0
        if attempt.consecutive_wrong >= 2 and idx > 0:
            idx -= 1
            attempt.consecutive_wrong = 0

    attempt.session_difficulty = DIFFICULTY_ORDER[idx]
    return attempt.session_difficulty


def _wrong_answer_tutor_hint(question: QuizQuestion, selected: str | None) -> str:
    """Short personalized hint when the student answers incorrectly."""
    correct = question.correct_answer or "see explanation"
    subtopic = f" on **{question.subtopic_tag}**" if question.subtopic_tag else ""
    if question.explanation:
        return (
            f"Not quite{subtopic}. You chose {selected or 'an incorrect option'}, "
            f"but the correct answer is **{correct}**. {question.explanation}"
        )
    return (
        f"That's not correct{subtopic}. The right answer is **{correct}**. "
        "Review the core concept and try a similar question next time."
    )


def submit_answer(
    db: Session,
    attempt_id: int,
    question_id: int,
    selected_answer: str | None,
    user_id: int,
    text_answer: str | None = None,
) -> dict:
    attempt = db.query(QuizAttempt).filter(
        QuizAttempt.id == attempt_id,
        QuizAttempt.user_id == user_id,
    ).first()
    if not attempt:
        return None
    if attempt.completed:
        return {"error": "This quiz attempt has already been completed"}

    question = db.query(QuizQuestion).filter(
        QuizQuestion.id == question_id,
        QuizQuestion.quiz_id == attempt.quiz_id,
    ).first()
    if not question:
        return None

    existing_answer = db.query(QuizAnswer).filter(
        QuizAnswer.attempt_id == attempt_id,
        QuizAnswer.question_id == question_id,
    ).first()
    if existing_answer:
        return {"error": "This question has already been answered"}

    quiz = attempt.quiz
    is_adaptive_session = quiz and quiz.difficulty == "adaptive"

    if question.question_type == "short_answer" or not question.correct_answer:
        from app.services.ai_service import evaluate_short_answer_with_ai

        eval_result = evaluate_short_answer_with_ai(
            question_text=question.question_text,
            ideal_answer=question.ideal_answer or question.explanation,
            student_answer=text_answer or "",
            difficulty_tag=question.difficulty_tag or "medium",
        )
        is_correct = eval_result["is_correct"]
        explanation = eval_result["feedback"]

        answer = QuizAnswer(
            attempt_id=attempt_id,
            question_id=question_id,
            selected_answer=None,
            text_answer=text_answer,
            is_correct=is_correct,
        )
        db.add(answer)

        new_difficulty = None
        tutor_hint = None
        if is_adaptive_session:
            new_difficulty = _adjust_session_difficulty(attempt, is_correct)
        if not is_correct:
            tutor_hint = explanation

        db.commit()

        result = {
            "is_correct": is_correct,
            "correct_answer": question.ideal_answer or "No standard options",
            "explanation": explanation,
            "difficulty_tag": question.difficulty_tag,
            "subtopic_tag": question.subtopic_tag,
        }
        if is_adaptive_session:
            result["session_difficulty"] = new_difficulty
            result["adaptive_mode"] = True
        if tutor_hint:
            result["tutor_hint"] = tutor_hint
        return result

    selected_answer = (selected_answer or "").strip().upper()
    if selected_answer not in {"A", "B", "C", "D"}:
        return {"error": "Selected answer must be one of A, B, C, or D"}

    is_correct = selected_answer == question.correct_answer.upper()

    answer = QuizAnswer(
        attempt_id=attempt_id,
        question_id=question_id,
        selected_answer=selected_answer,
        text_answer=None,
        is_correct=is_correct,
    )
    db.add(answer)

    new_difficulty = None
    tutor_hint = None
    if is_adaptive_session:
        new_difficulty = _adjust_session_difficulty(attempt, is_correct)
    if not is_correct:
        tutor_hint = _wrong_answer_tutor_hint(question, selected_answer)

    db.commit()

    result = {
        "is_correct": is_correct,
        "correct_answer": question.correct_answer,
        "explanation": question.explanation,
        "difficulty_tag": question.difficulty_tag,
        "subtopic_tag": question.subtopic_tag,
    }
    if is_adaptive_session:
        result["session_difficulty"] = new_difficulty
        result["adaptive_mode"] = True
    if tutor_hint:
        result["tutor_hint"] = tutor_hint
    return result


def record_quiz_topic_performance(db: Session, attempt: QuizAttempt) -> None:
    """Update topic-wise analytics after a quiz is completed."""
    from app.models.student_intelligence import StudentProfile, TopicPerformance
    from app.services.helena_engine import get_or_create_profile

    if not attempt.quiz:
        return

    profile = get_or_create_profile(db, attempt.user_id)
    quiz = attempt.quiz
    topic_name = quiz.topic or quiz.subject or "General"
    subject_name = quiz.subject or topic_name

    tp = db.query(TopicPerformance).filter(
        TopicPerformance.profile_id == profile.id,
        TopicPerformance.topic == topic_name,
    ).first()

    if not tp:
        tp = TopicPerformance(
            profile_id=profile.id,
            user_id=attempt.user_id,
            topic=topic_name,
            subject=subject_name,
        )
        db.add(tp)

    prev_attempts = tp.quiz_attempts or 0
    prev_avg = tp.quiz_avg_score or 0.0
    score = float(attempt.score or 0)

    tp.quiz_attempts = prev_attempts + 1
    tp.quiz_avg_score = round(
        ((prev_avg * prev_attempts) + score) / tp.quiz_attempts, 1
    )
    tp.quiz_last_score = round(score, 1)
    if score > (tp.quiz_best_score or 0):
        tp.quiz_best_score = round(score, 1)

    if score >= 90:
        tp.mastery_level = 4
        tp.mastery_label = "mastered"
    elif score >= 75:
        tp.mastery_level = 3
        tp.mastery_label = "proficient"
    elif score >= 55:
        tp.mastery_level = 2
        tp.mastery_label = "learning"
    else:
        tp.mastery_level = 1
        tp.mastery_label = "struggling"

    tp.needs_revision = score < 65
    tp.revision_priority = 3 if score < 50 else (2 if score < 65 else 0)
    tp.last_updated_at = utc_now()

    # Track per-subtopic weak areas from wrong answers
    wrong_answers = db.query(QuizAnswer).filter(
        QuizAnswer.attempt_id == attempt.id,
        QuizAnswer.is_correct == False,
    ).all()
    for wa in wrong_answers:
        if wa.question and wa.question.subtopic_tag:
            sub_tp = db.query(TopicPerformance).filter(
                TopicPerformance.profile_id == profile.id,
                TopicPerformance.topic == wa.question.subtopic_tag,
            ).first()
            if not sub_tp:
                sub_tp = TopicPerformance(
                    profile_id=profile.id,
                    user_id=attempt.user_id,
                    topic=wa.question.subtopic_tag,
                    subject=subject_name,
                    mastery_level=1,
                    mastery_label="struggling",
                    needs_revision=True,
                    revision_priority=2,
                )
                db.add(sub_tp)
            else:
                sub_tp.needs_revision = True
                sub_tp.mastery_level = min(sub_tp.mastery_level or 2, 2)
                sub_tp.mastery_label = "struggling"

    db.commit()


def complete_attempt(db: Session, attempt_id: int, user_id: int) -> dict:
    attempt = db.query(QuizAttempt).filter(
        QuizAttempt.id == attempt_id,
        QuizAttempt.user_id == user_id,
    ).first()
    if not attempt:
        return None

    correct = db.query(QuizAnswer).filter(
        QuizAnswer.attempt_id == attempt_id,
        QuizAnswer.is_correct == True,
    ).count()

    answered = db.query(QuizAnswer).filter(
        QuizAnswer.attempt_id == attempt_id,
    ).count()
    total = max(attempt.total_questions, answered, 1)
    attempt.correct_answers = correct
    attempt.score = round((correct / total) * 100, 1)
    attempt.completed = True
    attempt.completed_at = utc_now()
    db.commit()

    record_quiz_topic_performance(db, attempt)

    weak_subtopics = []
    wrong = db.query(QuizAnswer).filter(
        QuizAnswer.attempt_id == attempt_id,
        QuizAnswer.is_correct == False,
    ).all()
    seen = set()
    for wa in wrong:
        if wa.question and wa.question.subtopic_tag and wa.question.subtopic_tag not in seen:
            weak_subtopics.append(wa.question.subtopic_tag)
            seen.add(wa.question.subtopic_tag)

    feedback = generate_quiz_completion_feedback(
        subject=attempt.quiz.subject if attempt.quiz else "General",
        topic=attempt.quiz.topic if attempt.quiz else None,
        score=attempt.score,
        correct=correct,
        total=total,
        weak_subtopics=weak_subtopics,
        session_difficulty=attempt.session_difficulty,
        is_adaptive=attempt.quiz.difficulty == "adaptive" if attempt.quiz else False,
    )

    db.refresh(attempt)
    return {
        "attempt": attempt,
        "personalized_feedback": feedback,
        "weak_subtopics": weak_subtopics,
        "session_difficulty": attempt.session_difficulty,
    }


def get_quiz_analytics(db: Session, user_id: int) -> dict:
    """Topic-wise student performance analytics for quizzes."""
    from app.models.student_intelligence import TopicPerformance

    performances = db.query(TopicPerformance).filter(
        TopicPerformance.user_id == user_id,
        TopicPerformance.quiz_attempts > 0,
    ).order_by(TopicPerformance.last_updated_at.desc()).all()

    attempts = db.query(QuizAttempt).filter(
        QuizAttempt.user_id == user_id,
        QuizAttempt.completed == True,
    ).order_by(QuizAttempt.completed_at.desc()).limit(20).all()

    weak_topics = [
        {
            "topic": tp.topic,
            "subject": tp.subject,
            "avg_score": tp.quiz_avg_score,
            "attempts": tp.quiz_attempts,
            "mastery_level": tp.mastery_level,
            "mastery_label": tp.mastery_label,
            "needs_revision": tp.needs_revision,
        }
        for tp in performances
        if tp.mastery_level <= 2
    ]

    strong_topics = [
        {
            "topic": tp.topic,
            "subject": tp.subject,
            "avg_score": tp.quiz_avg_score,
            "mastery_label": tp.mastery_label,
        }
        for tp in performances
        if tp.mastery_level >= 3
    ]

    total_quizzes = len(attempts)
    avg_score = (
        sum(a.score for a in attempts) / total_quizzes if total_quizzes else 0
    )

    return {
        "total_quizzes": total_quizzes,
        "overall_avg_score": round(avg_score, 1),
        "weak_topics": weak_topics[:10],
        "strong_topics": strong_topics[:10],
        "topic_performances": [
            {
                "topic": tp.topic,
                "subject": tp.subject,
                "quiz_attempts": tp.quiz_attempts,
                "avg_score": tp.quiz_avg_score,
                "best_score": tp.quiz_best_score,
                "last_score": tp.quiz_last_score,
                "mastery_level": tp.mastery_level,
                "mastery_label": tp.mastery_label,
                "trend": tp.trend,
                "needs_revision": tp.needs_revision,
            }
            for tp in performances
        ],
        "recent_attempts": [
            {
                "attempt_id": a.id,
                "quiz_title": a.quiz.title if a.quiz else "Unknown",
                "subject": a.quiz.subject if a.quiz else "Unknown",
                "topic": a.quiz.topic if a.quiz else None,
                "score": a.score,
                "completed_at": str(a.completed_at),
            }
            for a in attempts[:10]
        ],
    }
