from sqlalchemy import (
    Column, Integer, String, DateTime, Text,
    ForeignKey, Float, Boolean
)
from sqlalchemy.orm import relationship
from app.database import Base
from app.utils.time import utc_now


class Quiz(Base):
    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    title = Column(String(200), nullable=False)
    subject = Column(String(100), nullable=False)
    topic = Column(String(200), nullable=True)
    difficulty = Column(String(20), default="medium")
    class_grade = Column(String(50), nullable=True)
    quiz_type = Column(String(20), default="mcq", nullable=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    questions = relationship("QuizQuestion", back_populates="quiz", cascade="all, delete-orphan")
    attempts = relationship("QuizAttempt", back_populates="quiz", cascade="all, delete-orphan")


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id"), nullable=False)
    question_text = Column(Text, nullable=False)
    option_a = Column(String(500), nullable=True)
    option_b = Column(String(500), nullable=True)
    option_c = Column(String(500), nullable=True)
    option_d = Column(String(500), nullable=True)
    correct_answer = Column(String(1), nullable=True)  # A, B, C, D (optional for short answers)
    ideal_answer = Column(Text, nullable=True)  # Detailed reference answer for short answer
    question_type = Column(String(20), default="mcq", nullable=True)  # mcq, true_false, short_answer
    difficulty_tag = Column(String(20), nullable=True)  # easy, medium, hard, expert
    subtopic_tag = Column(String(200), nullable=True)  # PDF chapter / subtopic covered
    explanation = Column(Text, nullable=True)
    order_num = Column(Integer, default=0)

    quiz = relationship("Quiz", back_populates="questions")
    answers = relationship("QuizAnswer", back_populates="question")


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    quiz_id = Column(Integer, ForeignKey("quizzes.id"), nullable=False)
    score = Column(Float, default=0.0)
    total_questions = Column(Integer, default=0)
    correct_answers = Column(Integer, default=0)
    completed = Column(Boolean, default=False)
    session_difficulty = Column(String(20), default="medium")
    consecutive_correct = Column(Integer, default=0)
    consecutive_wrong = Column(Integer, default=0)
    started_at = Column(DateTime, default=utc_now)
    completed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="quiz_attempts")
    quiz = relationship("Quiz", back_populates="attempts")
    answers = relationship("QuizAnswer", back_populates="attempt")


class QuizAnswer(Base):
    __tablename__ = "quiz_answers"

    id = Column(Integer, primary_key=True, index=True)
    attempt_id = Column(Integer, ForeignKey("quiz_attempts.id"), nullable=False)
    question_id = Column(
        Integer, ForeignKey("quiz_questions.id"), nullable=False
    )
    selected_answer = Column(String(1), nullable=True)  # A, B, C, D (nullable for short answer)
    text_answer = Column(Text, nullable=True)  # Free text response for short answer
    is_correct = Column(Boolean, default=False)
    answered_at = Column(DateTime, default=utc_now)

    attempt = relationship("QuizAttempt", back_populates="answers")
    question = relationship("QuizQuestion", back_populates="answers")
