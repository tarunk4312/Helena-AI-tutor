import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.auth_middleware import get_current_user
from app.models.user import User
from app.models.quiz import Quiz, QuizAttempt
from app.services.quiz_service import (
    create_quiz_from_ai,
    start_quiz_attempt,
    submit_answer,
    complete_attempt,
    get_quiz_analytics,
)
from app.utils.pdf_utils import extract_structured_content

logger = logging.getLogger("ai-tutor")

router = APIRouter(prefix="/api/quiz", tags=["Quiz"])

QUIZ_TYPE_ALIASES = {
    "multiple choice": "mcq",
    "multiple_choice": "mcq",
    "mcq": "mcq",
    "true / false": "true_false",
    "true/false": "true_false",
    "true_false": "true_false",
    "short answer": "short_answer",
    "short_answer": "short_answer",
    "mixed": "mixed",
    "mixed formats": "mixed",
}


def _normalize_quiz_type(value: str) -> str:
    key = (value or "mcq").strip().lower().replace("-", "_")
    return QUIZ_TYPE_ALIASES.get(key, key)


def _normalize_difficulty(value: str) -> str:
    key = (value or "medium").strip().lower()
    if key in {"adaptive ai", "adaptive_ai", "adaptive ai (ai recommended)"}:
        return "adaptive"
    return key


def _serialize_quiz(quiz: Quiz, extra: dict | None = None) -> dict:
    if not quiz.questions:
        raise HTTPException(
            status_code=500,
            detail=_quiz_error_detail(
                "Invalid response received.",
                "empty_quiz",
            ),
        )
    payload: dict[str, Any] = {
        "id": quiz.id,
        "title": quiz.title,
        "subject": quiz.subject,
        "topic": getattr(quiz, "topic", None),
        "difficulty": quiz.difficulty,
        "class_grade": quiz.class_grade,
        "quiz_type": quiz.quiz_type,
        "description": quiz.description,
        "questions": [
            {
                "id": q.id,
                "question_text": q.question_text,
                "option_a": q.option_a,
                "option_b": q.option_b,
                "option_c": q.option_c,
                "option_d": q.option_d,
                "question_type": q.question_type,
                "ideal_answer": q.ideal_answer,
                "difficulty_tag": q.difficulty_tag,
                "order_num": q.order_num,
            }
            for q in quiz.questions
        ],
    }
    if extra:
        payload.update(extra)
    return payload


def _quiz_error_detail(message: str, code: str = "quiz_error") -> dict:
    return {
        "success": False,
        "message": _clean_error_message(message),
        "code": code,
    }


def _clean_error_message(value: Any, fallback: str = "Failed to generate quiz.") -> str:
    if value is None:
        return fallback
    if isinstance(value, str):
        text = value.strip()
        return text if text and text != "[object Object]" else fallback
    if isinstance(value, dict):
        for key in ("message", "error", "detail", "reason"):
            if key in value:
                return _clean_error_message(value.get(key), fallback)
        return fallback
    if isinstance(value, list):
        for item in value:
            message = _clean_error_message(item, "")
            if message:
                return message
        return fallback
    return str(value) if str(value) != "[object Object]" else fallback


def _friendly_quiz_error(exc: Exception) -> tuple[int, str, str]:
    raw_message = _clean_error_message(getattr(exc, "detail", None) or str(exc))
    lower = raw_message.lower()
    status_code = getattr(exc, "status_code", None) or 500

    if "api key" in lower or "not configured" in lower or "no ai provider" in lower:
        return 503, "AI service temporarily unavailable.", "ai_service_unavailable"
    if "rate limit" in lower or "429" in lower or "quota" in lower:
        return 429, "AI service is rate limited. Please try again shortly.", "rate_limited"
    if "timeout" in lower or "timed out" in lower:
        return 504, "Quiz generation timed out. Please try again.", "timeout"
    if "json" in lower or "parse" in lower or "invalid response" in lower:
        return 502, "Invalid response received.", "invalid_ai_response"
    if 400 <= status_code < 500:
        return status_code, raw_message, "invalid_request"
    return status_code, raw_message or "Failed to generate quiz.", "quiz_generation_failed"


def _structured_quiz_exception(exc: Exception, fallback: str = "Failed to generate quiz.") -> HTTPException:
    status_code, message, code = _friendly_quiz_error(exc)
    if message == "Failed to generate quiz." and fallback:
        message = fallback
    return HTTPException(
        status_code=status_code,
        detail=_quiz_error_detail(message, code),
    )


class GenerateQuizRequest(BaseModel):
    subject: str = Field(..., min_length=1, max_length=100)
    class_grade: str = Field(..., min_length=1, max_length=100)
    topic: str = Field(..., min_length=1, max_length=500)
    quiz_type: str = Field("mcq", pattern="^(mcq|true_false|short_answer|mixed)$")
    num_questions: int = Field(5, ge=1, le=30)
    difficulty: str = Field("medium", pattern="^(easy|medium|hard|expert|adaptive)$")

    @model_validator(mode="before")
    @classmethod
    def normalize_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        if data.get("subject"):
            data["subject"] = str(data["subject"]).strip()
        if data.get("class_grade"):
            data["class_grade"] = str(data["class_grade"]).strip()
        if data.get("topic"):
            data["topic"] = str(data["topic"]).strip()
        if data.get("quiz_type"):
            data["quiz_type"] = _normalize_quiz_type(str(data["quiz_type"]))
        if data.get("difficulty"):
            data["difficulty"] = _normalize_difficulty(str(data["difficulty"]))
        if data.get("num_questions") is not None:
            try:
                data["num_questions"] = int(data["num_questions"])
            except (TypeError, ValueError):
                data["num_questions"] = 5
        return data


class GenerateQuizFromPDFTopicRequest(BaseModel):
    content_hash: str = Field(..., min_length=8, max_length=64)
    topics: list[str] = Field(..., min_length=1)
    subject: str = Field(..., min_length=1, max_length=100)
    class_grade: str = Field(..., min_length=1, max_length=100)
    quiz_type: str = Field("mcq", pattern="^(mcq|true_false|short_answer|mixed)$")
    num_questions: int = Field(5, ge=1, le=30)
    difficulty: str = Field("medium", pattern="^(easy|medium|hard|expert|adaptive)$")

    @model_validator(mode="before")
    @classmethod
    def normalize_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        if data.get("quiz_type"):
            data["quiz_type"] = _normalize_quiz_type(str(data["quiz_type"]))
        if data.get("difficulty"):
            data["difficulty"] = _normalize_difficulty(str(data["difficulty"]))
        if data.get("topics"):
            data["topics"] = [str(t).strip() for t in data["topics"] if str(t).strip()]
        if data.get("num_questions") is not None:
            try:
                data["num_questions"] = int(data["num_questions"])
            except (TypeError, ValueError):
                data["num_questions"] = 5
        return data


class SubmitAnswerRequest(BaseModel):
    attempt_id: int = Field(..., ge=1)
    question_id: int = Field(..., ge=1)
    selected_answer: str | None = Field(None, max_length=500)
    text_answer: str | None = Field(None, max_length=2000)

    @field_validator("selected_answer")
    @classmethod
    def normalize_answer(cls, value: str | None) -> str | None:
        if value:
            return value.strip().upper()
        return value


@router.post("/generate")
def generate_quiz(
    request: GenerateQuizRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    logger.info(
        "POST /quiz/generate user=%s subject=%s topic=%s type=%s count=%s difficulty=%s",
        current_user.id,
        request.subject,
        request.topic[:80],
        request.quiz_type,
        request.num_questions,
        request.difficulty,
    )
    try:
        quiz = create_quiz_from_ai(
            db=db,
            topic=request.topic,
            num_questions=request.num_questions,
            difficulty=request.difficulty,
            user_id=current_user.id,
            subject=request.subject,
            class_grade=request.class_grade,
            quiz_type=request.quiz_type,
        )
        logger.info("Quiz created id=%s questions=%s", quiz.id, len(quiz.questions))
        return _serialize_quiz(quiz)
    except HTTPException as exc:
        raise _structured_quiz_exception(exc, "Failed to generate quiz.") from exc
    except Exception as exc:
        logger.exception("Quiz generation failed for user=%s: %s", current_user.id, exc)
        raise _structured_quiz_exception(exc, "Failed to generate quiz.") from exc


@router.post("/generate/pdf")
async def generate_quiz_from_pdf(
    file: UploadFile = File(...),
    subject: str = Form(...),
    class_grade: str = Form(...),
    quiz_type: str = Form("mcq"),
    num_questions: int = Form(5),
    difficulty: str = Form("medium"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    logger.info(
        "POST /quiz/generate/pdf user=%s file=%s subject=%s",
        current_user.id,
        file.filename,
        subject,
    )
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail=_quiz_error_detail("Only PDF files are supported", "invalid_file"),
        )

    try:
        contents = await file.read()
        logger.info("PDF received: %s bytes", len(contents))

        structured = extract_structured_content(contents, file.filename)
        text_content = structured["text_content"]
        extracted_topics = structured["topics"]
        title = structured["title"]
        content_hash = structured["content_hash"]
        logger.info(
            "PDF parsed: title=%s topics=%s text_len=%s",
            title,
            len(extracted_topics),
            len(text_content),
        )

        if not text_content.strip():
            raise HTTPException(
                status_code=400,
                detail="Could not extract readable text from this PDF. Use a text-based PDF or add OCR.",
            )

        from app.services.cache_service import set_cache, cache_pdf_topics

        set_cache(f"pdf_text:{content_hash}", text_content, ttl=86400)
        set_cache(f"pdf_title:{content_hash}", title, ttl=86400)
        cache_pdf_topics(content_hash, extracted_topics)

        quiz = create_quiz_from_ai(
            db=db,
            topic=f"PDF: {title}",
            num_questions=num_questions,
            difficulty=_normalize_difficulty(difficulty),
            user_id=current_user.id,
            context_text=text_content,
            extracted_topics=extracted_topics,
            subject=subject.strip(),
            class_grade=class_grade.strip(),
            quiz_type=_normalize_quiz_type(quiz_type),
        )
        logger.info("PDF quiz created id=%s questions=%s", quiz.id, len(quiz.questions))

        return _serialize_quiz(
            quiz,
            extra={
                "topics": extracted_topics,
                "content_hash": content_hash,
            },
        )
    except HTTPException as exc:
        raise _structured_quiz_exception(exc, "Failed to generate quiz from PDF.") from exc
    except Exception as exc:
        logger.exception("PDF quiz generation failed: %s", exc)
        raise _structured_quiz_exception(exc, "Failed to generate quiz from PDF.") from exc


@router.post("/pdf/topics")
async def extract_pdf_topics(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """Extract and return topics from a PDF syllabus without generating a quiz yet."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail=_quiz_error_detail("Only PDF files are supported", "invalid_file"),
        )

    try:
        contents = await file.read()
        logger.info("PDF topic extraction: file=%s bytes=%s", file.filename, len(contents))
        structured = extract_structured_content(contents, file.filename)

        from app.services.cache_service import set_cache, cache_pdf_topics

        set_cache(f"pdf_text:{structured['content_hash']}", structured["text_content"], ttl=86400)
        set_cache(f"pdf_title:{structured['content_hash']}", structured["title"], ttl=86400)
        cache_pdf_topics(structured["content_hash"], structured["topics"])

        return {
            "content_hash": structured["content_hash"],
            "title": structured["title"],
            "topics": structured["topics"],
            "chapters": structured.get("chapters", []),
        }
    except HTTPException as exc:
        raise _structured_quiz_exception(exc, "Failed to extract topics from PDF.") from exc
    except Exception as exc:
        logger.exception("PDF topic extraction failed: %s", exc)
        raise _structured_quiz_exception(exc, "Failed to extract topics from PDF.") from exc


@router.post("/generate/pdf-topic")
def generate_quiz_from_pdf_topic(
    request: GenerateQuizFromPDFTopicRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate a quiz focused on specific selected topics/chapters of an uploaded PDF."""
    from app.services.cache_service import get_cache

    logger.info(
        "POST /quiz/generate/pdf-topic user=%s hash=%s topics=%s",
        current_user.id,
        request.content_hash,
        len(request.topics),
    )

    text_content = get_cache(f"pdf_text:{request.content_hash}")
    title = get_cache(f"pdf_title:{request.content_hash}") or "PDF Syllabus"

    if not text_content:
        raise HTTPException(
            status_code=400,
            detail=_quiz_error_detail(
                "PDF content not found or expired. Please upload the PDF again.",
                "pdf_content_expired",
            ),
        )

    try:
        topics_list = request.topics
        topic_name = f"PDF: {title} ({', '.join(topics_list[:2])})"[:500]

        quiz = create_quiz_from_ai(
            db=db,
            topic=topic_name,
            num_questions=request.num_questions,
            difficulty=request.difficulty,
            user_id=current_user.id,
            context_text=text_content,
            extracted_topics=topics_list,
            subject=request.subject,
            class_grade=request.class_grade,
            quiz_type=request.quiz_type,
        )
        logger.info("PDF-topic quiz created id=%s questions=%s", quiz.id, len(quiz.questions))
        return _serialize_quiz(quiz)
    except HTTPException as exc:
        raise _structured_quiz_exception(exc, "Failed to generate topic-specific quiz.") from exc
    except Exception as exc:
        logger.exception("PDF-topic quiz generation failed: %s", exc)
        raise _structured_quiz_exception(exc, "Failed to generate topic-specific quiz.") from exc


@router.post("/start/{quiz_id}")
def start_quiz(
    quiz_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    attempt = start_quiz_attempt(db, current_user.id, quiz_id)
    if not attempt:
        raise HTTPException(
            status_code=404,
            detail=_quiz_error_detail("Quiz not found", "quiz_not_found"),
        )

    return {
        "attempt_id": attempt.id,
        "quiz_id": attempt.quiz_id,
        "total_questions": attempt.total_questions,
        "session_difficulty": attempt.session_difficulty,
        "adaptive_mode": attempt.quiz.difficulty == "adaptive" if attempt.quiz else False,
    }


@router.post("/answer")
def answer_question(
    request: SubmitAnswerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = submit_answer(
        db=db,
        attempt_id=request.attempt_id,
        question_id=request.question_id,
        selected_answer=request.selected_answer,
        user_id=current_user.id,
        text_answer=request.text_answer,
    )
    if not result:
        raise HTTPException(
            status_code=404,
            detail=_quiz_error_detail("Question or attempt not found", "question_or_attempt_not_found"),
        )
    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=_quiz_error_detail(result["error"], "answer_rejected"),
        )

    return result


@router.post("/complete/{attempt_id}")
def finish_quiz(
    attempt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = complete_attempt(db, attempt_id, current_user.id)
    if not result:
        raise HTTPException(
            status_code=404,
            detail=_quiz_error_detail("Attempt not found", "attempt_not_found"),
        )

    attempt = result["attempt"]

    try:
        from app.services.helena_engine import sync_student_intelligence, record_study_session

        record_study_session(
            db,
            user_id=current_user.id,
            session_type="quiz",
            subject=attempt.quiz.subject if attempt.quiz else None,
            topic=attempt.quiz.topic if attempt.quiz else None,
            score=attempt.score,
            questions_answered=attempt.total_questions,
            correct_answers=attempt.correct_answers,
            duration_minutes=5,
        )
        sync_student_intelligence(db, current_user.id)
    except Exception as exc:
        logger.warning("Helena sync failed after quiz: %s", exc)

    try:
        from app.services.dashboard_analytics_service import sync_learning_progress
        sync_learning_progress(db, current_user.id)
    except Exception as exc:
        logger.warning("Dashboard sync after quiz failed: %s", exc)

    return {
        "attempt_id": attempt.id,
        "score": attempt.score,
        "correct_answers": attempt.correct_answers,
        "total_questions": attempt.total_questions,
        "completed_at": str(attempt.completed_at),
        "personalized_feedback": result.get("personalized_feedback", ""),
        "weak_subtopics": result.get("weak_subtopics", []),
        "session_difficulty": result.get("session_difficulty"),
        "adaptive_mode": attempt.quiz.difficulty == "adaptive" if attempt.quiz else False,
    }


@router.get("/analytics")
def quiz_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_quiz_analytics(db, current_user.id)


@router.get("/history")
def quiz_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    attempts = db.query(QuizAttempt).filter(
        QuizAttempt.user_id == current_user.id,
        QuizAttempt.completed == True,
    ).order_by(QuizAttempt.completed_at.desc()).all()

    return [
        {
            "attempt_id": a.id,
            "quiz_title": a.quiz.title if a.quiz else "Unknown",
            "subject": a.quiz.subject if a.quiz else "Unknown",
            "score": a.score,
            "correct_answers": a.correct_answers,
            "total_questions": a.total_questions,
            "completed_at": str(a.completed_at),
        }
        for a in attempts
    ]
