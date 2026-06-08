"""Robust JSON parsing for AI-generated quiz payloads."""

from __future__ import annotations

import json
import logging
import re

logger = logging.getLogger("ai-tutor")


def strip_json_fence(text: str) -> str:
    content = (text or "").strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?", "", content, flags=re.IGNORECASE).strip()
        content = re.sub(r"```$", "", content).strip()
    start = content.find("{")
    end = content.rfind("}")
    if start >= 0 and end > start:
        return content[start : end + 1]
    return content


def repair_json_string(raw: str) -> str:
    """Best-effort repair for truncated or slightly malformed AI JSON."""
    text = strip_json_fence(raw)
    if not text:
        return text

    # Remove trailing commas before } or ]
    text = re.sub(r",\s*([}\]])", r"\1", text)

    # Close unterminated string at end (common truncation pattern)
    if text.count('"') % 2 == 1:
        text = text + '"'

    # Balance braces/brackets
    open_braces = text.count("{") - text.count("}")
    open_brackets = text.count("[") - text.count("]")
    if open_brackets > 0:
        text += "]" * open_brackets
    if open_braces > 0:
        text += "}" * open_braces

    return text


def parse_quiz_json(raw: str) -> dict | None:
    """Parse quiz JSON from AI output; returns None if unrecoverable."""
    if not raw or not raw.strip():
        logger.warning("Quiz JSON parsing failure: empty AI response")
        return None

    attempts = [
        strip_json_fence(raw),
        repair_json_string(raw),
    ]

    for idx, candidate in enumerate(attempts):
        if not candidate:
            continue
        try:
            data = json.loads(candidate)
            if isinstance(data, dict) and isinstance(data.get("questions"), list):
                return data
        except json.JSONDecodeError as exc:
            logger.debug("Quiz JSON parse attempt %s failed: %s", idx + 1, exc)

    logger.warning(
        "Quiz JSON parsing failure: invalid AI response preview=%r",
        raw[:500],
    )
    return None
