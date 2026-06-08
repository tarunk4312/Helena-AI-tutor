"""Application service for the rebuilt chatbot."""

from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass
from typing import Iterable

from sqlalchemy.orm import Session

from app.config import settings
from app.models.conversation import Conversation, Message
from app.models.quiz import QuizAttempt
from app.models.user import User
from app.services.ai_provider import ChatMessage, estimate_tokens, get_chat_provider
from app.services.chat_cache import build_cache_key, chat_response_cache
from app.services.chat_prompts import TUTOR_SYSTEM_PROMPT
from app.utils.time import utc_now


@dataclass
class PreparedChatRun:
    provider_name: str
    model: str
    messages: list[ChatMessage]
    prompt_tokens: int
    cache_key: str


@dataclass
class ChatCompletion:
    text: str
    provider_name: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    cached: bool


def list_user_conversations(db: Session, user_id: int, limit: int = 80) -> list[Conversation]:
    return (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id, Conversation.archived.is_(False))
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .all()
    )


def create_conversation(
    db: Session,
    user_id: int,
    *,
    title: str = "New Conversation",
    subject: str | None = None,
    session_id: str | None = None,
) -> Conversation:
    provider = get_chat_provider()
    conv = Conversation(
        user_id=user_id,
        title=clean_title(title),
        subject=clean_optional(subject),
        session_id=session_id or uuid.uuid4().hex,
        provider=provider.name,
        model=provider.model,
    )
    db.add(conv)
    db.flush()
    return conv


def get_owned_conversation(db: Session, user_id: int, conversation_id: int) -> Conversation | None:
    return (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
            Conversation.archived.is_(False),
        )
        .first()
    )


def get_or_create_conversation(
    db: Session,
    user: User,
    *,
    conversation_id: int | None,
    first_message: str,
    subject: str | None,
    session_id: str | None = None,
) -> Conversation:
    if conversation_id:
        conv = get_owned_conversation(db, user.id, conversation_id)
        if conv:
            if subject and not conv.subject:
                conv.subject = clean_optional(subject)
            return conv
        return None
    return create_conversation(
        db,
        user.id,
        title=title_from_message(first_message),
        subject=subject,
        session_id=session_id,
    )


def save_message(
    db: Session,
    *,
    conversation_id: int,
    role: str,
    content: str,
    provider_name: str | None = None,
    model: str | None = None,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    latency_ms: int | None = None,
    error: str | None = None,
    metadata: dict | None = None,
) -> Message:
    content = (content or "").strip()
    msg = Message(
        conversation_id=conversation_id,
        role=role,
        content=content,
        tokens_used=estimate_tokens(content),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        provider=provider_name,
        model=model,
        latency_ms=latency_ms,
        error=error,
        message_metadata=json.dumps(metadata or {}, ensure_ascii=False),
    )
    db.add(msg)
    return msg


def prepare_chat_run(
    db: Session,
    *,
    user: User,
    conversation: Conversation,
    current_message: str,
    subject: str | None,
) -> PreparedChatRun:
    provider = get_chat_provider()
    history = [
        {"role": message.role, "content": message.content}
        for message in conversation.messages
        if message.role in {"user", "assistant"} and message.content
    ]
    history.append({"role": "user", "content": current_message.strip()})
    profile = build_student_profile(db, user)
    system_prompt = build_system_prompt(
        profile=profile,
        subject=subject or conversation.subject,
        latest_message=current_message,
    )
    model_messages = optimize_context(history, system_prompt)
    prompt_tokens = sum(estimate_tokens(m.get("content")) for m in model_messages)
    cache_key = build_cache_key(
        provider=provider.name,
        model=provider.model,
        subject=subject or conversation.subject,
        messages=model_messages,
    )
    return PreparedChatRun(
        provider_name=provider.name,
        model=provider.model,
        messages=model_messages,
        prompt_tokens=prompt_tokens,
        cache_key=cache_key,
    )


async def complete_chat(run: PreparedChatRun) -> ChatCompletion:
    cached = chat_response_cache.get(run.cache_key)
    if cached:
        text = str(cached)
        return ChatCompletion(
            text=text,
            provider_name=run.provider_name,
            model=run.model,
            prompt_tokens=run.prompt_tokens,
            completion_tokens=estimate_tokens(text),
            latency_ms=0,
            cached=True,
        )

    provider = get_chat_provider()
    start = time.perf_counter()
    text = await provider.complete(run.messages)
    latency_ms = int((time.perf_counter() - start) * 1000)
    chat_response_cache.set(run.cache_key, text)
    return ChatCompletion(
        text=text,
        provider_name=provider.name,
        model=provider.model,
        prompt_tokens=run.prompt_tokens,
        completion_tokens=estimate_tokens(text),
        latency_ms=latency_ms,
        cached=False,
    )


def build_student_profile(db: Session, user: User) -> dict:
    """Build rich student profile using Helena's intelligence engine."""
    try:
        from app.services.helena_engine import build_rich_student_context
        return build_rich_student_context(db, user.id)
    except Exception:
        pass

    # Fallback to basic profile
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user.id, QuizAttempt.completed.is_(True))
        .all()
    )
    subject_stats: dict[str, list[float]] = {}
    for attempt in attempts:
        subject = (attempt.quiz.subject if attempt.quiz else None) or "General"
        subject_stats.setdefault(subject, []).append(float(attempt.score or 0))

    weak_subjects: list[str] = []
    strong_subjects: list[str] = []
    for subject, scores in subject_stats.items():
        mean = sum(scores) / len(scores)
        if mean < 65:
            weak_subjects.append(subject)
        elif mean >= 82:
            strong_subjects.append(subject)

    avg_score = None
    if attempts:
        avg_score = sum(float(a.score or 0) for a in attempts) / len(attempts)

    return {
        "name": user.full_name or user.username,
        "grade_class": user.grade_class or "Not specified",
        "favorite_subject": user.favorite_subject or "Not specified",
        "avg_score": avg_score,
        "weak_subjects": weak_subjects[:5],
        "strong_subjects": strong_subjects[:5],
    }


def build_system_prompt(*, profile: dict, subject: str | None, latest_message: str) -> str:
    intent = detect_intent(latest_message)
    mood = detect_mood(latest_message)
    parts = [TUTOR_SYSTEM_PROMPT, "\n\n## Student Profile (use this to personalize every response):"]

    name = profile.get("name") or profile.get("full_name") or "Student"
    parts.append(f"- **Name**: {name}")
    parts.append(f"- **Grade/Class**: {profile.get('grade') or profile.get('grade_class') or 'Not specified'}")
    parts.append(f"- **Favorite Subject**: {profile.get('favorite_subject') or 'Not specified'}")

    avg = profile.get("avg_score")
    if avg is not None:
        parts.append(f"- **Average Quiz Score**: {avg:.1f}%")

    weak = profile.get("weak_topics") or profile.get("weak_subjects") or []
    strong = profile.get("strong_topics") or profile.get("strong_subjects") or []
    mastered = profile.get("mastered_topics") or []
    recommended = profile.get("recommended_topics") or []

    if weak:
        parts.append(f"- **Needs extra help in**: {', '.join(weak[:5])}")
    if strong:
        parts.append(f"- **Strong areas**: {', '.join(strong[:5])}")
    if mastered:
        parts.append(f"- **Mastered topics**: {', '.join(mastered[:3])}")
    if recommended:
        parts.append(f"- **Helena recommends reviewing**: {', '.join(recommended[:3])}")

    streak = profile.get("study_streak", 0)
    if streak:
        parts.append(f"- **Study streak**: {streak} days")

    engagement = profile.get("engagement_score")
    if engagement is not None:
        parts.append(f"- **Engagement level**: {profile.get('motivation_level', 'medium')} ({engagement:.0f}/100)")

    recent_scores = profile.get("recent_quiz_scores", [])
    if recent_scores:
        score_summary = ", ".join(f"{s['topic']}: {s['score']:.0f}%" for s in recent_scores[:3])
        parts.append(f"- **Recent quiz scores**: {score_summary}")

    roadmap = profile.get("roadmap")
    if roadmap:
        parts.append(f"- **Current roadmap**: {roadmap.get('subject')} — {roadmap.get('progress')} completed")

    achievements = profile.get("achievements", [])
    if achievements:
        parts.append(f"- **Recent achievements**: {', '.join(achievements[:3])}")

    if subject:
        parts.append(f"\n**Current subject focus**: {subject}")

    parts.append(f"\n**Detected intent**: {intent}")
    parts.append(f"**Detected mood**: {mood}")

    parts.append(
        "\n\n**Instructions**: Use the student profile above to make your response feel personal. "
        "Reference their specific weak topics, scores, or achievements when relevant. "
        "Adapt your explanation depth to their performance level. "
        "Do NOT mention that you are reading a profile — just respond naturally as their personal tutor."
    )
    return "\n".join(parts)


def optimize_context(history: list[ChatMessage], system_prompt: str) -> list[ChatMessage]:
    clean_history = [
        {"role": normalize_role(m.get("role")), "content": str(m.get("content") or "").strip()}
        for m in history
        if str(m.get("content") or "").strip()
    ]
    max_messages = max(8, settings.AI_MAX_CONTEXT_MESSAGES)
    if len(clean_history) <= max_messages:
        selected = clean_history
    else:
        recent_count = min(16, max_messages)
        recent = clean_history[-recent_count:]
        older = clean_history[:-recent_count]
        important = select_important_messages(older, max_messages - recent_count)
        selected = important + recent

    return [{"role": "system", "content": system_prompt}] + selected


def select_important_messages(messages: list[ChatMessage], limit: int) -> list[ChatMessage]:
    if limit <= 0:
        return []
    scored = []
    for index, message in enumerate(messages):
        content = message.get("content", "")
        score = 0.0
        lower = content.lower()
        if message.get("role") == "user":
            score += 0.4
        if "?" in content:
            score += 0.5
        if "```" in content or "error" in lower or "traceback" in lower:
            score += 0.8
        if any(word in lower for word in ["confused", "stuck", "why", "how", "solve", "explain", "example"]):
            score += 0.7
        score += min(len(content) / 1200, 0.4)
        score += index / max(len(messages), 1) * 0.2
        scored.append((score, index, message))
    scored.sort(key=lambda item: item[0], reverse=True)
    selected = sorted(scored[:limit], key=lambda item: item[1])
    return [message for _, _, message in selected]


def detect_intent(message: str) -> str:
    text = (message or "").lower()
    if any(word in text for word in ["solve", "calculate", "derive", "prove", "equation"]):
        return "step-by-step problem solving"
    if any(word in text for word in ["error", "bug", "traceback", "debug", "not working"]):
        return "debugging help"
    if any(word in text for word in ["plan", "roadmap", "schedule", "study"]):
        return "learning plan"
    if any(word in text for word in ["explain", "what is", "why", "how does", "define"]):
        return "concept explanation"
    if any(word in text for word in ["quiz", "test me", "practice"]):
        return "practice generation"
    return "general tutoring"


def detect_mood(message: str) -> str:
    text = (message or "").lower()
    if any(word in text for word in ["stuck", "confused", "lost", "frustrated", "hate", "can't"]):
        return "frustrated or unsure"
    if any(word in text for word in ["awesome", "interesting", "cool", "love", "excited"]):
        return "engaged"
    return "neutral"


def normalize_role(role: str | None) -> str:
    return "assistant" if role == "assistant" else "user"


def title_from_message(message: str) -> str:
    words = re.sub(r"\s+", " ", re.sub(r"[^\w\s-]", "", message or "")).strip().split()
    title = " ".join(words[:7]).strip()
    return clean_title(title or "New Conversation")


def clean_title(title: str) -> str:
    normalized = re.sub(r"\s+", " ", (title or "New Conversation")).strip()
    return normalized[:200] or "New Conversation"


def clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = re.sub(r"\s+", " ", value).strip()
    return normalized[:100] or None


def stream_chunks(text: str, size: int = 42) -> Iterable[str]:
    for start in range(0, len(text), size):
        yield text[start:start + size]


def touch_conversation(conversation: Conversation, run: PreparedChatRun | None = None) -> None:
    conversation.updated_at = utc_now()
    if run:
        conversation.provider = run.provider_name
        conversation.model = run.model
