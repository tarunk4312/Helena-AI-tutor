"""Clean chatbot API: conversations, persistence, and streaming AI responses."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.auth_middleware import get_current_user
from app.middleware.rate_limiter import chat_rate_limit
from app.models.conversation import Conversation, Message
from app.models.user import User
from app.services.ai_provider import ChatProviderError, estimate_tokens, get_chat_provider, provider_status
from app.services.chat_cache import chat_response_cache
from app.services.chat_service import (
    PreparedChatRun,
    build_student_profile,
    build_system_prompt,
    clean_optional,
    clean_title,
    complete_chat,
    create_conversation,
    get_or_create_conversation,
    get_owned_conversation,
    list_user_conversations,
    optimize_context,
    prepare_chat_run,
    save_message,
    stream_chunks,
    title_from_message,
    touch_conversation,
)

logger = logging.getLogger("ai-tutor")
router = APIRouter(prefix="/api/chat", tags=["Chat"])


class SendMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=12000)
    conversation_id: Optional[int] = Field(None, ge=1)
    subject: Optional[str] = Field(None, max_length=100)
    session_id: Optional[str] = Field(None, max_length=64)


class CreateConversationRequest(BaseModel):
    title: str = Field(default="New Conversation", min_length=1, max_length=200)
    subject: Optional[str] = Field(None, max_length=100)
    session_id: Optional[str] = Field(None, max_length=64)


class RenameConversationRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class AskAboutRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=6000)
    context: Optional[str] = Field(None, max_length=6000)
    subject: Optional[str] = Field(None, max_length=100)


def serialize_conversation(conversation: Conversation) -> dict:
    return {
        "id": conversation.id,
        "title": conversation.title,
        "subject": conversation.subject,
        "session_id": conversation.session_id,
        "provider": conversation.provider,
        "model": conversation.model,
        "created_at": str(conversation.created_at),
        "updated_at": str(conversation.updated_at),
        "message_count": len(conversation.messages),
    }


def serialize_message(message: Message) -> dict:
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "tokens_used": message.tokens_used,
        "provider": message.provider,
        "model": message.model,
        "created_at": str(message.created_at),
    }


def sse(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/providers")
def get_providers(current_user: User = Depends(get_current_user)):
    return {"providers": provider_status()}


@router.post("/conversations")
def create_chat_conversation(
    request: CreateConversationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = create_conversation(
        db,
        current_user.id,
        title=request.title,
        subject=request.subject,
        session_id=request.session_id,
    )
    db.commit()
    db.refresh(conversation)
    return serialize_conversation(conversation)


@router.get("/conversations")
def get_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return [serialize_conversation(c) for c in list_user_conversations(db, current_user.id)]


@router.get("/conversations/{conversation_id}/messages")
def get_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = get_owned_conversation(db, current_user.id, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return [serialize_message(m) for m in conversation.messages if m.role != "system"]


@router.patch("/conversations/{conversation_id}")
def rename_conversation(
    conversation_id: int,
    request: RenameConversationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = get_owned_conversation(db, current_user.id, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conversation.title = clean_title(request.title)
    db.commit()
    return {"id": conversation.id, "title": conversation.title}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conversation = get_owned_conversation(db, current_user.id, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete(conversation)
    db.commit()
    return {"message": "Conversation deleted"}


@router.post("/send")
@chat_rate_limit()
async def send_message(
    request: Request,
    payload: SendMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    message_text = payload.message.strip()
    subject = clean_optional(payload.subject)
    conversation = get_or_create_conversation(
        db,
        current_user,
        conversation_id=payload.conversation_id,
        first_message=message_text,
        subject=subject,
        session_id=payload.session_id,
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    run = prepare_chat_run(
        db,
        user=current_user,
        conversation=conversation,
        current_message=message_text,
        subject=subject,
    )
    user_message = save_message(
        db,
        conversation_id=conversation.id,
        role="user",
        content=message_text,
        metadata={"subject": subject},
    )
    touch_conversation(conversation, run)
    db.commit()
    db.refresh(user_message)

    try:
        completion = await complete_chat(run)
    except ChatProviderError as exc:
        logger.warning("Chat provider failure: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="The AI provider is temporarily unavailable. Please try again in a moment.",
        ) from exc

    assistant_message = save_message(
        db,
        conversation_id=conversation.id,
        role="assistant",
        content=completion.text,
        provider_name=completion.provider_name,
        model=completion.model,
        prompt_tokens=completion.prompt_tokens,
        completion_tokens=completion.completion_tokens,
        latency_ms=completion.latency_ms,
        metadata={"cached": completion.cached, "subject": subject},
    )
    touch_conversation(conversation, run)
    db.commit()
    db.refresh(assistant_message)

    try:
        from app.services.dashboard_analytics_service import record_chat_activity
        record_chat_activity(db, current_user.id, message_text, subject)
        db.commit()
    except Exception as exc:
        logger.warning("Dashboard chat activity sync failed: %s", exc)

    return {
        "conversation_id": conversation.id,
        "provider": completion.provider_name,
        "model": completion.model,
        "cached": completion.cached,
        "usage": {
            "prompt_tokens": completion.prompt_tokens,
            "completion_tokens": completion.completion_tokens,
            "total_tokens": completion.prompt_tokens + completion.completion_tokens,
            "latency_ms": completion.latency_ms,
        },
        "user_message": serialize_message(user_message),
        "ai_response": serialize_message(assistant_message),
    }


@router.post("/stream")
@chat_rate_limit()
async def stream_message(
    request: Request,
    payload: SendMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    message_text = payload.message.strip()
    subject = clean_optional(payload.subject)
    conversation = get_or_create_conversation(
        db,
        current_user,
        conversation_id=payload.conversation_id,
        first_message=message_text,
        subject=subject,
        session_id=payload.session_id,
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    run = prepare_chat_run(
        db,
        user=current_user,
        conversation=conversation,
        current_message=message_text,
        subject=subject,
    )
    user_message = save_message(
        db,
        conversation_id=conversation.id,
        role="user",
        content=message_text,
        metadata={"subject": subject},
    )
    touch_conversation(conversation, run)
    db.commit()
    db.refresh(user_message)
    conversation_id = conversation.id
    user_message_id = user_message.id

    async def event_generator():
        provider = get_chat_provider()
        full_response = ""
        start = time.perf_counter()
        cached = False

        yield sse(
            {
                "type": "start",
                "conversation_id": conversation_id,
                "user_message_id": user_message_id,
                "provider": run.provider_name,
                "model": run.model,
            }
        )

        try:
            cached_text = chat_response_cache.get(run.cache_key)
            if cached_text:
                cached = True
                for chunk in stream_chunks(str(cached_text)):
                    full_response += chunk
                    yield sse({"type": "delta", "content": chunk})
                    await asyncio.sleep(0.001)
            else:
                async for chunk in provider.stream(run.messages):
                    full_response += chunk
                    yield sse({"type": "delta", "content": chunk})

            if not cached:
                chat_response_cache.set(run.cache_key, full_response)

            latency_ms = int((time.perf_counter() - start) * 1000)
            assistant_message = save_message(
                db,
                conversation_id=conversation_id,
                role="assistant",
                content=full_response,
                provider_name=run.provider_name,
                model=run.model,
                prompt_tokens=run.prompt_tokens,
                completion_tokens=estimate_tokens(full_response),
                latency_ms=latency_ms,
                metadata={"cached": cached, "subject": subject},
            )
            conversation_obj = db.query(Conversation).filter(Conversation.id == conversation_id).first()
            if conversation_obj:
                touch_conversation(conversation_obj, run)
            db.commit()
            db.refresh(assistant_message)

            try:
                from app.services.dashboard_analytics_service import record_chat_activity
                record_chat_activity(db, current_user.id, message_text, subject)
                db.commit()
            except Exception as exc:
                logger.warning("Dashboard chat activity sync failed: %s", exc)

            yield sse(
                {
                    "type": "done",
                    "message_id": assistant_message.id,
                    "cached": cached,
                    "usage": {
                        "prompt_tokens": run.prompt_tokens,
                        "completion_tokens": estimate_tokens(full_response),
                        "total_tokens": run.prompt_tokens + estimate_tokens(full_response),
                        "latency_ms": latency_ms,
                    },
                }
            )
        except asyncio.CancelledError:
            if full_response.strip():
                assistant_message = save_message(
                    db,
                    conversation_id=conversation_id,
                    role="assistant",
                    content=full_response,
                    provider_name=run.provider_name,
                    model=run.model,
                    prompt_tokens=run.prompt_tokens,
                    completion_tokens=estimate_tokens(full_response),
                    metadata={"stopped": True, "subject": subject},
                )
                conversation_obj = db.query(Conversation).filter(Conversation.id == conversation_id).first()
                if conversation_obj:
                    touch_conversation(conversation_obj, run)
                db.commit()
                db.refresh(assistant_message)
            raise
        except ChatProviderError as exc:
            logger.warning("Streaming provider failure: %s", exc)
            yield sse(
                {
                    "type": "error",
                    "message": "The AI provider is temporarily unavailable. Please try again in a moment.",
                }
            )
        except Exception:
            logger.exception("Unexpected streaming failure")
            yield sse({"type": "error", "message": "Something went wrong while generating the response."})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.post("/ask-about")
@chat_rate_limit()
async def ask_about(
    request: Request,
    payload: AskAboutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = build_student_profile(db, current_user)
    user_text = payload.question.strip()
    if payload.context:
        user_text = f"Context:\n{payload.context.strip()}\n\nQuestion:\n{user_text}"

    provider = get_chat_provider()
    messages = optimize_context(
        [{"role": "user", "content": user_text}],
        build_system_prompt(
            profile=profile,
            subject=payload.subject,
            latest_message=payload.question,
        ),
    )
    prompt_tokens = sum(estimate_tokens(m.get("content")) for m in messages)
    run = PreparedChatRun(
        provider_name=provider.name,
        model=provider.model,
        messages=messages,
        prompt_tokens=prompt_tokens,
        cache_key=f"ask-about:{current_user.id}:{payload.subject or ''}:{hash(user_text)}",
    )
    try:
        completion = await complete_chat(run)
    except ChatProviderError as exc:
        logger.warning("Ask-about provider failure: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="The AI provider is temporarily unavailable. Please try again in a moment.",
        ) from exc
    return {
        "answer": completion.text,
        "provider": completion.provider_name,
        "model": completion.model,
        "cached": completion.cached,
    }


class FeedbackRequest(BaseModel):
    helpful: bool


@router.post("/messages/{message_id}/feedback")
def submit_message_feedback(
    message_id: int,
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    message = db.query(Message).join(Conversation).filter(
        Message.id == message_id,
        Conversation.user_id == current_user.id
    ).first()
    
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
        
    metadata = {}
    if message.message_metadata:
        try:
            metadata = json.loads(message.message_metadata)
        except Exception:
            pass
            
    metadata["feedback_helpful"] = payload.helpful
    message.message_metadata = json.dumps(metadata)
    db.commit()
    
    return {"message_id": message.id, "feedback": payload.helpful}


@router.post("/upload")
async def upload_chat_file(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    if not file.filename.lower().endswith(('.pdf', '.txt', '.py', '.js', '.html', '.css', '.json', '.md')):
        raise HTTPException(status_code=400, detail="Unsupported file format")
        
    try:
        contents = await file.read()
        if file.filename.lower().endswith('.pdf'):
            from app.utils.pdf_utils import read_pdf_text
            text = read_pdf_text(contents)
        else:
            text = contents.decode('utf-8', errors='ignore')
            
        return {
            "filename": file.filename,
            "content_snippet": text[:4000],
            "char_count": len(text)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process file: {str(e)}")
