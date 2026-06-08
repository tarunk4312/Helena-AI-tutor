"""Validators to keep quiz questions academic and on-topic."""

import re

# Phrases that indicate generic study-coaching rather than subject content
GENERIC_QUESTION_PATTERNS = [
    r"how\s+to\s+improve\s+.+\s+skills?",
    r"what\s+should\s+you\s+do\s+after\s+(making\s+)?mistakes?",
    r"study\s+habits?",
    r"learning\s+strateg",
    r"how\s+can\s+you\s+become\s+a\s+better\s+student",
    r"tips?\s+for\s+studying",
    r"time\s+management\s+for\s+students",
    r"how\s+to\s+prepare\s+for\s+exams?\s+in\s+general",
    r"ways?\s+to\s+boost\s+your\s+grades?",
    r"how\s+to\s+stay\s+motivated",
    r"effective\s+note[\s-]?taking",
    r"how\s+to\s+memorize\s+better",
]


def is_generic_study_question(question_text: str) -> bool:
    """Return True if the question is generic study advice, not academic content."""
    if not question_text or not question_text.strip():
        return True
    normalized = question_text.strip().lower()
    for pattern in GENERIC_QUESTION_PATTERNS:
        if re.search(pattern, normalized, re.IGNORECASE):
            return True
    return False


def filter_academic_questions(questions: list[dict]) -> list[dict]:
    """Remove generic coaching questions from a generated question list."""
    return [
        q for q in questions
        if isinstance(q, dict)
        and q.get("question_text")
        and not is_generic_study_question(q["question_text"])
    ]
