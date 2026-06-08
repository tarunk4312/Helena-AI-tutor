"""Provider-neutral AI chat clients with streaming support."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import AsyncGenerator, Iterable

import httpx

from app.config import settings

logger = logging.getLogger("ai-tutor")

ChatMessage = dict[str, str]


class ChatProviderError(Exception):
    def __init__(self, message: str, *, status_code: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


@dataclass(frozen=True)
class ProviderInfo:
    name: str
    model: str
    configured: bool


def estimate_tokens(text: str | None) -> int:
    if not text:
        return 0
    return max(1, int(len(text.split()) * 1.35) + len(text) // 280)


class BaseChatProvider:
    name = "base"

    def __init__(self, model: str):
        self.model = model

    @property
    def configured(self) -> bool:
        return True

    @property
    def info(self) -> ProviderInfo:
        return ProviderInfo(self.name, self.model, self.configured)

    async def stream(self, messages: list[ChatMessage]) -> AsyncGenerator[str, None]:
        raise NotImplementedError

    async def complete(self, messages: list[ChatMessage]) -> str:
        parts: list[str] = []
        async for chunk in self.stream(messages):
            parts.append(chunk)
        return "".join(parts)

    async def _sleep_before_retry(self, attempt: int) -> None:
        await asyncio.sleep(min(2.0, 0.35 * (2 ** attempt)))


class OpenAIChatProvider(BaseChatProvider):
    name = "openai"

    def __init__(self):
        super().__init__(settings.AI_MODEL or settings.OPENAI_MODEL)
        self.base_url = settings.OPENAI_BASE_URL
        self.api_key = settings.OPENAI_API_KEY

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    async def stream(self, messages: list[ChatMessage]) -> AsyncGenerator[str, None]:
        if not self.configured:
            raise ChatProviderError("OpenAI is not configured. Set OPENAI_API_KEY.", retryable=False)

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": settings.AI_TEMPERATURE,
            "max_tokens": settings.AI_MAX_OUTPUT_TOKENS,
            "stream": True,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/chat/completions"
        yielded = False

        for attempt in range(3):
            try:
                timeout = httpx.Timeout(settings.AI_TIMEOUT_SECONDS, read=None)
                async with httpx.AsyncClient(timeout=timeout) as client:
                    async with client.stream("POST", url, json=payload, headers=headers) as response:
                        if response.status_code >= 400:
                            detail = await _response_error_detail(response)
                            raise ChatProviderError(
                                detail,
                                status_code=response.status_code,
                                retryable=response.status_code in {408, 409, 429, 500, 502, 503, 504},
                            )
                        async for line in response.aiter_lines():
                            if not line.startswith("data: "):
                                continue
                            data = line[6:].strip()
                            if data == "[DONE]":
                                return
                            try:
                                payload_line = json.loads(data)
                            except json.JSONDecodeError:
                                continue
                            delta = (
                                payload_line.get("choices", [{}])[0]
                                .get("delta", {})
                                .get("content")
                            )
                            if delta:
                                yielded = True
                                yield delta
                        return
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if yielded or attempt == 2:
                    raise ChatProviderError("OpenAI request failed. Please try again.", retryable=True) from exc
                await self._sleep_before_retry(attempt)
            except ChatProviderError:
                if yielded:
                    raise
                if attempt == 2:
                    raise
                await self._sleep_before_retry(attempt)


class GeminiChatProvider(BaseChatProvider):
    name = "gemini"

    def __init__(self):
        model = settings.AI_MODEL or settings.GEMINI_MODEL
        # Prefer stable flash models; legacy names often 404 on v1beta
        legacy_map = {
            "gemini-1.5-pro": "gemini-2.5-flash",
            "gemini-1.5-flash": "gemini-2.5-flash",
            "gemini-pro": "gemini-2.5-flash",
        }
        model = legacy_map.get(model, model)
        super().__init__(model)
        self.api_key = settings.GOOGLE_API_KEY
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    async def stream(self, messages: list[ChatMessage]) -> AsyncGenerator[str, None]:
        if not self.configured:
            raise ChatProviderError("Gemini is not configured. Set GOOGLE_API_KEY.", retryable=False)

        system_text, gemini_messages = _split_system_for_gemini(messages)
        payload = {
            "contents": gemini_messages,
            "generationConfig": {
                "temperature": settings.AI_TEMPERATURE,
                "topP": 0.95,
                "maxOutputTokens": settings.AI_MAX_OUTPUT_TOKENS,
            },
        }
        if system_text:
            payload["systemInstruction"] = {"parts": [{"text": system_text}]}

        yielded = False
        last_error: ChatProviderError | None = None
        headers = {"x-goog-api-key": self.api_key}

        for model in _gemini_model_candidates(self.model):
            url = f"{self.base_url}/models/{model}:streamGenerateContent?alt=sse"
            for attempt in range(3):
                try:
                    timeout = httpx.Timeout(settings.AI_TIMEOUT_SECONDS, read=None)
                    async with httpx.AsyncClient(timeout=timeout) as client:
                        async with client.stream("POST", url, json=payload, headers=headers) as response:
                            if response.status_code >= 400:
                                detail = await _response_error_detail(response)
                                raise ChatProviderError(
                                    detail,
                                    status_code=response.status_code,
                                    retryable=response.status_code in {408, 429, 500, 502, 503, 504},
                                )
                            self.model = model
                            async for line in response.aiter_lines():
                                if not line.startswith("data: "):
                                    continue
                                try:
                                    event = json.loads(line[6:])
                                except json.JSONDecodeError:
                                    continue
                                parts = (
                                    event.get("candidates", [{}])[0]
                                    .get("content", {})
                                    .get("parts", [])
                                )
                                for part in parts:
                                    text = part.get("text")
                                    if text:
                                        yielded = True
                                        yield text
                            return
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    last_error = ChatProviderError("Gemini request failed. Please try again.", retryable=True)
                    if yielded or attempt == 2:
                        raise last_error from exc
                    await self._sleep_before_retry(attempt)
                except ChatProviderError as exc:
                    last_error = exc
                    if yielded:
                        raise
                    if exc.status_code == 404:
                        break
                    if attempt == 2:
                        break
                    await self._sleep_before_retry(attempt)

        raise last_error or ChatProviderError("Gemini request failed.", retryable=False)


class AnthropicChatProvider(BaseChatProvider):
    name = "anthropic"

    def __init__(self):
        super().__init__(settings.AI_MODEL or settings.ANTHROPIC_MODEL)
        self.api_key = settings.ANTHROPIC_API_KEY

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    async def stream(self, messages: list[ChatMessage]) -> AsyncGenerator[str, None]:
        if not self.configured:
            raise ChatProviderError("Anthropic is not configured. Set ANTHROPIC_API_KEY.", retryable=False)

        system_text, anthropic_messages = _split_system_for_anthropic(messages)
        payload = {
            "model": self.model,
            "messages": anthropic_messages,
            "system": system_text or "",
            "temperature": settings.AI_TEMPERATURE,
            "max_tokens": settings.AI_MAX_OUTPUT_TOKENS,
            "stream": True,
        }
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        yielded = False

        for attempt in range(3):
            try:
                timeout = httpx.Timeout(settings.AI_TIMEOUT_SECONDS, read=None)
                async with httpx.AsyncClient(timeout=timeout) as client:
                    async with client.stream(
                        "POST",
                        "https://api.anthropic.com/v1/messages",
                        json=payload,
                        headers=headers,
                    ) as response:
                        if response.status_code >= 400:
                            detail = await _response_error_detail(response)
                            raise ChatProviderError(
                                detail,
                                status_code=response.status_code,
                                retryable=response.status_code in {408, 409, 429, 500, 502, 503, 504},
                            )
                        async for line in response.aiter_lines():
                            if not line.startswith("data: "):
                                continue
                            try:
                                event = json.loads(line[6:])
                            except json.JSONDecodeError:
                                continue
                            if event.get("type") == "content_block_delta":
                                text = event.get("delta", {}).get("text")
                                if text:
                                    yielded = True
                                    yield text
                            elif event.get("type") == "message_stop":
                                return
                        return
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if yielded or attempt == 2:
                    raise ChatProviderError("Anthropic request failed. Please try again.", retryable=True) from exc
                await self._sleep_before_retry(attempt)
            except ChatProviderError:
                if yielded:
                    raise
                if attempt == 2:
                    raise
                await self._sleep_before_retry(attempt)


class OllamaChatProvider(BaseChatProvider):
    name = "ollama"

    def __init__(self):
        super().__init__(settings.AI_MODEL or settings.OLLAMA_MODEL)
        self.base_url = settings.OLLAMA_BASE_URL

    async def stream(self, messages: list[ChatMessage]) -> AsyncGenerator[str, None]:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": settings.AI_TEMPERATURE,
                "num_predict": settings.AI_MAX_OUTPUT_TOKENS,
            },
        }
        yielded = False

        for attempt in range(2):
            try:
                timeout = httpx.Timeout(settings.AI_TIMEOUT_SECONDS, read=None)
                async with httpx.AsyncClient(timeout=timeout) as client:
                    async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as response:
                        if response.status_code >= 400:
                            detail = await _response_error_detail(response)
                            raise ChatProviderError(
                                detail,
                                status_code=response.status_code,
                                retryable=response.status_code in {408, 429, 500, 502, 503, 504},
                            )
                        async for line in response.aiter_lines():
                            if not line:
                                continue
                            try:
                                event = json.loads(line)
                            except json.JSONDecodeError:
                                continue
                            text = event.get("message", {}).get("content")
                            if text:
                                yielded = True
                                yield text
                            if event.get("done"):
                                return
                        return
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if yielded or attempt == 1:
                    raise ChatProviderError("Ollama is not reachable. Start Ollama or choose another provider.") from exc
                await self._sleep_before_retry(attempt)
            except ChatProviderError:
                if yielded:
                    raise
                if attempt == 1:
                    raise
                await self._sleep_before_retry(attempt)


class DemoTutorProvider(BaseChatProvider):
    name = "demo"

    def __init__(self):
        super().__init__("built-in-tutor")

    async def stream(self, messages: list[ChatMessage]) -> AsyncGenerator[str, None]:
        user_text = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
        system_text = " ".join(
            m.get("content", "") for m in messages if m.get("role") == "system"
        )
        if "strict JSON" in system_text or "Generate a" in user_text and "quiz" in user_text.lower():
            response = _demo_quiz_json(user_text)
        else:
            response = _demo_response(user_text)
        for chunk in _chunk_text(response, 36):
            await asyncio.sleep(0.005)
            yield chunk


def get_chat_provider() -> BaseChatProvider:
    requested = settings.AI_PROVIDER
    if requested == "openai":
        return OpenAIChatProvider()
    if requested == "gemini":
        return GeminiChatProvider()
    if requested == "anthropic":
        return AnthropicChatProvider()
    if requested == "ollama":
        return OllamaChatProvider()
    if requested == "demo":
        return DemoTutorProvider()

    candidates: list[BaseChatProvider] = [
        GeminiChatProvider(),
        OpenAIChatProvider(),
        AnthropicChatProvider(),
    ]
    for provider in candidates:
        if provider.configured:
            return provider
    return DemoTutorProvider()


def provider_status() -> list[dict[str, str | bool]]:
    providers: Iterable[BaseChatProvider] = [
        OpenAIChatProvider(),
        GeminiChatProvider(),
        AnthropicChatProvider(),
        OllamaChatProvider(),
        DemoTutorProvider(),
    ]
    active = get_chat_provider().name
    return [
        {
            "name": provider.name,
            "model": provider.model,
            "configured": provider.configured,
            "active": provider.name == active,
        }
        for provider in providers
    ]


async def _response_error_detail(response: httpx.Response) -> str:
    text = await response.aread()
    if not text:
        return f"Provider returned HTTP {response.status_code}."
    try:
        data = json.loads(text.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return text.decode("utf-8", errors="replace")[:500]

    if isinstance(data, dict):
        error = data.get("error")
        if isinstance(error, dict):
            return str(error.get("message") or error)
        if isinstance(error, str):
            return error
        if "message" in data:
            return str(data["message"])
    return str(data)[:500]


def _split_system_for_gemini(messages: list[ChatMessage]) -> tuple[str, list[dict]]:
    system_parts = [m["content"] for m in messages if m.get("role") == "system" and m.get("content")]
    contents = []
    last_role = None
    for message in messages:
        role = message.get("role")
        content = (message.get("content") or "").strip()
        if not content or role == "system":
            continue
        gemini_role = "model" if role == "assistant" else "user"
        if last_role == gemini_role and contents:
            contents[-1]["parts"][0]["text"] += f"\n\n{content}"
        else:
            contents.append({"role": gemini_role, "parts": [{"text": content}]})
            last_role = gemini_role
    return "\n\n".join(system_parts), contents or [{"role": "user", "parts": [{"text": "Hello"}]}]


def _gemini_model_candidates(primary: str) -> list[str]:
    """Try working models first to avoid slow 404/429 retry chains."""
    preferred = (
        primary,
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-1.5-flash",
    )
    candidates: list[str] = []
    for model in preferred:
        if model and model not in candidates:
            candidates.append(model)
    return candidates


def _split_system_for_anthropic(messages: list[ChatMessage]) -> tuple[str, list[dict[str, str]]]:
    system_parts = [m["content"] for m in messages if m.get("role") == "system" and m.get("content")]
    output: list[dict[str, str]] = []
    for message in messages:
        role = message.get("role")
        content = (message.get("content") or "").strip()
        if not content or role == "system":
            continue
        output.append({"role": "assistant" if role == "assistant" else "user", "content": content})
    return "\n\n".join(system_parts), output or [{"role": "user", "content": "Hello"}]


def _chunk_text(text: str, size: int) -> Iterable[str]:
    for start in range(0, len(text), size):
        yield text[start:start + size]


def _demo_quiz_json(user_text: str) -> str:
    """Offline quiz JSON when no cloud API key is available."""
    import re as _re

    num_match = _re.search(r"(\d+)\s+questions?", user_text, _re.I)
    num_q = min(30, max(1, int(num_match.group(1)) if num_match else 5))
    topic_match = _re.search(r"Topic/Chapter:\s*(.+?)(?:\n|$)", user_text, _re.I)
    topic = (topic_match.group(1).strip() if topic_match else "Core Concepts")[:120]
    subject_match = _re.search(r"Subject:\s*(.+?)(?:\n|$)", user_text, _re.I)
    subject = subject_match.group(1).strip() if subject_match else "General"

    questions = []
    for i in range(num_q):
        questions.append(
            {
                "question_text": f"[{subject}] Which statement best describes an essential concept of '{topic}'? (Q{i + 1})",
                "question_type": "mcq",
                "option_a": f"A core principle or mechanism related to {topic}",
                "option_b": "An unrelated historical event with no connection to the topic",
                "option_c": "A random guess with no scientific or academic basis",
                "option_d": "A misconception that contradicts established facts",
                "correct_answer": "A",
                "ideal_answer": "",
                "explanation": f"This question tests understanding of {topic} within {subject}.",
                "difficulty_tag": "medium",
            }
        )

    payload = {
        "title": f"Practice Quiz: {topic}",
        "description": f"Demo quiz on {topic} for {subject}.",
        "questions": questions,
    }
    return json.dumps(payload, ensure_ascii=False)


def _demo_response(user_text: str) -> str:
    cleaned = (user_text or "").strip()
    if not cleaned:
        return (
            "I am ready to help. Ask a question from any subject and I will break it down "
            "in a clear, step-by-step way."
        )

    lower = cleaned.lower()
    if any(token in lower for token in ["solve", "equation", "calculate", "="]):
        return (
            "Here is the best way to solve it:\n\n"
            "1. Identify what is known and what you need to find.\n"
            "2. Write the relevant formula or equation.\n"
            "3. Move one step at a time, keeping both sides balanced.\n"
            "4. Substitute your answer back into the original problem to check it.\n\n"
            "Share the exact numbers or equation and I will walk through the full solution."
        )
    if any(token in lower for token in ["python", "javascript", "code", "program"]):
        return (
            "For programming, the fastest path is to connect the idea to a small working example.\n\n"
            "```python\n"
            "def explain(topic):\n"
            "    return f\"Break {topic} into input, process, and output.\"\n"
            "```\n\n"
            "Tell me the exact concept or error you are working on, and I will explain the logic line by line."
        )
    return (
        f"Let's unpack **{cleaned[:120]}**.\n\n"
        "A good way to learn this is:\n\n"
        "1. Start with the plain-language definition.\n"
        "2. See one concrete example.\n"
        "3. Connect that example back to the rule or concept.\n"
        "4. Try a similar question yourself.\n\n"
        "The backend is currently in built-in tutor mode. Configure `AI_PROVIDER` plus an API key "
        "for OpenAI, Gemini, Anthropic, or Ollama to get full model-powered answers."
    )
