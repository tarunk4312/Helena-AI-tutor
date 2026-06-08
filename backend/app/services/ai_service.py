"""AI helpers for quizzes, roadmaps, and dashboard analysis.

The chatbot itself lives in app.services.chat_service. This module intentionally
contains no old chatbot state or route logic.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
from typing import Any

from app.services.ai_provider import (
    AnthropicChatProvider,
    ChatProviderError,
    DemoTutorProvider,
    GeminiChatProvider,
    OpenAIChatProvider,
    get_chat_provider,
)
from app.services.chat_prompts import ANALYSIS_SYSTEM_PROMPT, QUIZ_SYSTEM_PROMPT, TUTOR_SYSTEM_PROMPT
from app.utils.json_utils import parse_quiz_json, strip_json_fence
from app.utils.quiz_validators import filter_academic_questions, is_generic_study_question

logger = logging.getLogger("ai-tutor")


def _run_async(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    result: dict[str, Any] = {}

    def runner():
        try:
            result["value"] = asyncio.run(coro)
        except Exception as exc:  # pragma: no cover - re-raised below
            result["error"] = exc

    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    thread.join()
    if "error" in result:
        raise result["error"]
    return result.get("value")


async def _complete(system_prompt: str, user_prompt: str) -> str:
    provider = get_chat_provider()
    return await provider.complete(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    )


async def _complete_for_quiz(system_prompt: str, user_prompt: str) -> str:
    """Try configured provider chain so quiz generation survives rate limits."""
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    primary = get_chat_provider()
    providers = [primary]
    seen = {primary.name}
    for candidate in (
        GeminiChatProvider(),
        OpenAIChatProvider(),
        AnthropicChatProvider(),
        DemoTutorProvider(),
    ):
        if candidate.name not in seen:
            providers.append(candidate)
            seen.add(candidate.name)

    last_error: Exception | None = None
    for provider in providers:
        if not getattr(provider, "configured", True):
            continue
        try:
            logger.info("Quiz AI request via provider=%s model=%s", provider.name, provider.model)
            text = await provider.complete(messages)
            if text and text.strip():
                logger.info("Quiz AI response received from provider=%s (%s chars)", provider.name, len(text))
                return text
        except ChatProviderError as exc:
            last_error = exc
            logger.warning("Quiz AI provider %s failed: %s", provider.name, exc)
        except Exception as exc:
            last_error = exc
            logger.warning("Quiz AI provider %s unexpected error: %s", provider.name, exc)

    if last_error:
        raise last_error
    raise ChatProviderError("No AI provider available for quiz generation.", retryable=False)


def _validate_and_normalize_questions(
    data: dict, difficulty: str, num_questions: int
) -> list[dict]:
    """Validate AI quiz questions; return normalized list."""
    valid_questions: list[dict] = []
    for q in data.get("questions", []):
        if not isinstance(q, dict) or "question_text" not in q:
            continue
        if is_generic_study_question(q["question_text"]):
            continue

        q_type = q.get("question_type", "mcq").strip().lower()
        if q_type not in ["mcq", "true_false", "short_answer"]:
            q_type = "mcq"
        q["question_type"] = q_type

        q["option_a"] = q.get("option_a") or ""
        q["option_b"] = q.get("option_b") or ""
        q["option_c"] = q.get("option_c") or ""
        q["option_d"] = q.get("option_d") or ""
        q["correct_answer"] = (q.get("correct_answer") or "").strip().upper()
        q["ideal_answer"] = q.get("ideal_answer") or ""
        q["explanation"] = q.get("explanation") or ""
        q["difficulty_tag"] = q.get("difficulty_tag") or difficulty

        if q_type == "mcq":
            if not q["option_a"] or not q["option_b"] or not q["correct_answer"]:
                continue
        elif q_type == "true_false":
            q["option_a"] = "True"
            q["option_b"] = "False"
            q["option_c"] = ""
            q["option_d"] = ""
            if q["correct_answer"] not in ["A", "B"]:
                continue
        elif q_type == "short_answer":
            q["option_a"] = q["option_b"] = q["option_c"] = q["option_d"] = ""
            q["correct_answer"] = ""
            if not q["ideal_answer"]:
                q["ideal_answer"] = q.get("explanation") or "Refer to course material."

        valid_questions.append(q)

    return filter_academic_questions(valid_questions)[:num_questions]


def get_ai_response(
    messages: list,
    subject: str | None = None,
    mode: str = "chat",
    student_context: dict | None = None,
) -> str:
    normalized = normalize_messages(messages)
    user_prompt = normalized[-1]["content"] if normalized else ""
    if mode == "analysis":
        system_prompt = ANALYSIS_SYSTEM_PROMPT
    else:
        system_prompt = TUTOR_SYSTEM_PROMPT
        if subject:
            system_prompt += f"\n\nCurrent subject focus: {subject}"
        if student_context:
            system_prompt += "\n\nStudent profile: " + json.dumps(student_context, ensure_ascii=False)

    try:
        return _run_async(_complete(system_prompt, user_prompt))
    except ChatProviderError as exc:
        logger.warning("AI response provider failure: %s", exc)
        return "" if mode == "analysis" else get_fallback_response(user_prompt)
    except Exception as exc:
        logger.warning("AI response failure: %s", exc)
        return "" if mode == "analysis" else get_fallback_response(user_prompt)


def normalize_messages(messages) -> list[dict[str, str]]:
    if isinstance(messages, str):
        return [{"role": "user", "content": messages}]
    if not messages:
        return []
    return [
        {"role": item.get("role", "user"), "content": str(item.get("content", ""))}
        for item in messages
        if isinstance(item, dict) and str(item.get("content", "")).strip()
    ]


def generate_quiz_with_ai(
    topic: str,
    num_questions: int = 5,
    difficulty: str = "medium",
    context_text: str | None = None,
    extracted_topics: list[str] | None = None,
    subject: str | None = None,
    class_grade: str | None = None,
    quiz_type: str = "mcq",
) -> dict:
    num_questions = max(1, min(int(num_questions or 5), 30))
    logger.info(
        "Quiz generation started: topic=%s subject=%s grade=%s type=%s count=%s difficulty=%s pdf=%s",
        topic[:80],
        subject,
        class_grade,
        quiz_type,
        num_questions,
        difficulty,
        bool(context_text and len(context_text.strip()) > 100),
    )

    from app.services.cache_service import get_cached_quiz, cache_quiz

    cache_key = f"{topic}_{subject}_{class_grade}_{quiz_type}"
    cached = get_cached_quiz(cache_key, num_questions, difficulty)
    if cached:
        logger.info("Quiz cache HIT for %s", cache_key)
        return cached
    
    # Enhanced prompt for PDF-based quizzes
    topics_str = ""
    if extracted_topics:
        topics_str = "### EXTRACTED SYLLABUS TOPICS/CHAPTERS:\n"
        for t in extracted_topics[:30]:
            topics_str += f"- {t}\n"
        topics_str += "\n"
        
    prompt = (
        f"Generate a {quiz_type.upper()} quiz with {num_questions} questions at {difficulty.upper()} difficulty level.\n"
        f"Subject: {subject or 'General'}\n"
        f"Target Class/Grade level: {class_grade or 'General'}\n"
        f"Topic/Chapter: {topic}\n\n"
        f"{topics_str}"
    )

    if context_text and len(context_text.strip()) > 100:
        prompt += (
            f"IMPORTANT: Create questions DIRECTLY from the following source material.\n"
            f"Extract specific facts, concepts, formulas, processes, and relationships from this content:\n\n"
            f"--- SOURCE MATERIAL ---\n"
            f"{context_text[:15000]}\n"  # Increased to 15,000 chars for richer context
            f"--- END SOURCE MATERIAL ---\n\n"
            f"Requirements:\n"
            f"- All questions must be strictly based on the source material above.\n"
            f"- Use specific details, names, concepts, formulas, and facts from the text.\n"
            f"- Generate content-specific, high-quality, exam-level questions (e.g. testing scientific concepts, chemistry reactions, physics formulas, biological mechanisms) rather than generic study habits.\n"
            f"- Distribute the questions evenly across the extracted topics and chapters listed above.\n"
            f"- Avoid any generic or unrelated questions.\n"
            f"- For true_false quizzes, option_a must be 'True' and option_b 'False'. C and D must be empty.\n"
            f"- For short_answer quizzes, do not provide options or correct_answer (A-D). Instead, write a robust, concepts-rich reference answer in the ideal_answer field.\n"
            f"- For mixed quizzes, generate a balanced combination of MCQ, True/False, and Short Answer questions.\n"
        )
    else:
        prompt += (
            f"Requirements:\n"
            f"- Create conceptual and analytical questions specific to the topic, not just basic definitions.\n"
            f"- Strictly avoid generic study coaching or study advice questions.\n"
            f"- Match the academic depth of {class_grade or 'General'} level properly.\n"
            f"- For MCQ: Ensure all 4 options are plausible, but only one is correct.\n"
            f"- For True/False: option_a is 'True', option_b is 'False'. C and D are empty.\n"
            f"- For Short Answer: options are empty, correct_answer is empty, ideal_answer contains the correct reference explanation.\n"
            f"- For Mixed: generate a combination of MCQ, True/False, and Short Answer questions.\n"
        )
        if context_text:
            prompt += f"\nAdditional context to incorporate:\n{context_text[:10000]}"

    retry_suffix = (
        "\n\nCRITICAL: Return ONLY valid minified JSON matching the schema. "
        "Escape all quotes inside strings. No markdown fences."
    )

    for attempt in range(2):
        try:
            logger.info("Quiz AI request sent (attempt %s)", attempt + 1)
            raw = _run_async(_complete_for_quiz(QUIZ_SYSTEM_PROMPT, prompt + (retry_suffix if attempt else "")))
            logger.info("Quiz AI raw response length=%s", len(raw or ""))

            data = parse_quiz_json(raw or "")
            if not data:
                raise ValueError("Could not parse quiz JSON from AI response")

            valid_questions = _validate_and_normalize_questions(data, difficulty, num_questions)
            min_required = max(1, num_questions // 2)
            if len(valid_questions) < min_required:
                raise ValueError(f"Only {len(valid_questions)} valid questions after validation")

            data["questions"] = valid_questions
            if not data.get("title"):
                data["title"] = f"Quiz: {topic}"
            logger.info("Quiz generated successfully: %s questions", len(valid_questions))

            cache_quiz(cache_key, num_questions, difficulty, data)
            return data
        except Exception as exc:
            logger.warning("Quiz AI attempt %s failed: %s", attempt + 1, exc)
            if attempt == 1:
                break

    logger.warning("Quiz generation using local fallback templates for topic=%s", topic[:80])
    return get_fallback_quiz(topic, num_questions, difficulty, extracted_topics, quiz_type)


def extract_pdf_topics_with_ai(pdf_text: str, filename: str) -> dict:
    """
    Use AI to perform deep syllabus analysis and extract a high-quality, structured
    list of chapters and subtopics from the PDF content.
    """
    prompt = f"""You are an expert curriculum and syllabus analyzer.
Analyze the following text extracted from the document '{filename}' and perform a DEEP extraction of all chapters, topics, subtopics, and internal concepts.

DOCUMENT CONTENT:
--- START CONTENT ---
{pdf_text[:15000]}
--- END CONTENT ---

CRITICAL REQUIREMENTS:
1. Extract EVERY SINGLE chapter, main topic, subtopic, and internal granular concept mentioned. Do not skip any detail.
2. Return a clean, structured JSON object mapping each Chapter/Unit to its comprehensive list of Subtopics/Concepts.
3. Be highly content-specific. Extract actual concepts, theories, laws, equations, algorithms, or historical events rather than generic section headers.
4. If a topic has sub-topics, list all of them in the "topics" array for that chapter.
5. In "flat_topics", provide a single flat list of ALL extracted subtopics and internal topics, so they can be used individually for targeted quiz generation. Do NOT include broad overview names in flat_topics, only the specific concepts.
6. Ignore general text, intro remarks, author names, or page numbers.

Return ONLY a valid JSON object matching the following structure (no markdown wrapper, no extra text):
{{
  "title": "Clean, descriptive title of the document or syllabus",
  "chapters": [
    {{
      "title": "Chapter or Unit Title",
      "topics": ["Specific Subtopic 1", "Specific Subtopic 2", "Internal Concept 3"]
    }}
  ],
  "flat_topics": ["Specific Subtopic 1", "Specific Subtopic 2", "Internal Concept 3"]
}}
"""
    system_prompt = "You are a professional academic curriculum analyzer. Extract clean, structured syllabus topics as JSON only."
    
    try:
        raw = _run_async(_complete(system_prompt, prompt))
        data = json.loads(strip_json_fence(raw))
        if isinstance(data, dict) and "flat_topics" in data and len(data["flat_topics"]) > 0:
            return data
        raise ValueError("Invalid topics JSON response")
    except Exception as exc:
        from app.services.ai_provider import ChatProviderError
        from fastapi import HTTPException
        if isinstance(exc, ChatProviderError):
            logger.error("AI topic extraction rate limit / API error: %s", exc)
            raise HTTPException(status_code=exc.status_code or 503, detail=str(exc))
        
        logger.warning("AI topic extraction parsing failed: %s, using regex fallback", exc)
        # Fallback to regex-based extraction
        fallback_topics = _extract_topics_from_text(pdf_text)
        return {
            "title": filename.replace(".pdf", "").replace("_", " ").title(),
            "chapters": [{"title": "General Content", "topics": fallback_topics}],
            "flat_topics": fallback_topics or ["General Overview"]
        }


def analyze_syllabus_pdf(pdf_text: str, subject: str, grade: str, db: Session = None) -> dict:
    """Analyze syllabus PDF and extract structured learning data with detailed topics
    
    Uses caching to prevent repeated API calls for the same PDF
    """
    
    # Try to get from cache first
    if db:
        from app.services.ai_cache import AICacheService
        
        # Generate cache key from PDF content hash
        import hashlib
        pdf_hash = hashlib.sha256(pdf_text.encode()).hexdigest()[:16]
        
        cached = AICacheService.get_cached_response(
            db,
            'syllabus_analysis',
            pdf_hash=pdf_hash,
            subject=subject,
            grade=grade
        )
        
        if cached:
            logger.info(f"Using cached syllabus analysis for {subject} - {grade}")
            return cached
    
    # First, try to extract topics directly from the PDF text
    extracted_topics = _extract_topics_from_text(pdf_text)
    
    # Check throttling before making API call
    from app.services.ai_cache import request_throttler
    import time
    
    can_request, wait_time = request_throttler.can_make_request('syllabus_analysis')
    if not can_request:
        logger.warning(f"Request throttled, waiting {wait_time:.1f}s")
        time.sleep(wait_time)
    
    prompt = f"""Analyze this {subject} syllabus for {grade} and extract EVERY topic mentioned.

SYLLABUS CONTENT:
{pdf_text[:10000]}

CRITICAL REQUIREMENTS:
1. Extract EVERY single topic, subtopic, and concept mentioned in the syllabus
2. Preserve the EXACT names and terminology from the syllabus
3. Maintain the original sequence and structure
4. Include chapter numbers, section numbers, and marks if mentioned
5. Extract specific formulas, theorems, or concepts by name
6. Do NOT create generic topics - use EXACT text from syllabus

Return ONLY valid JSON with this structure:
{{
  "topics": [
    {{
      "name": "Exact topic name from syllabus",
      "chapter": "Chapter name or number",
      "marks": 10,
      "difficulty": "easy|medium|hard",
      "estimated_hours": 3,
      "subtopics": ["Subtopic 1", "Subtopic 2"],
      "keywords": ["keyword1", "keyword2"]
    }}
  ],
  "chapters": [
    {{
      "chapter_number": 1,
      "title": "Exact chapter title from syllabus",
      "topics": ["Topic 1 exact name", "Topic 2 exact name"],
      "estimated_hours": 8,
      "difficulty": "easy|medium|hard",
      "marks": 20
    }}
  ],
  "total_topics": 22,
  "total_estimated_hours": 120,
  "total_marks": 100,
  "exam_pattern": "Description of exam pattern if mentioned"
}}

IMPORTANT: Extract topics EXACTLY as written in the syllabus. Do not paraphrase or generalize."""
    
    system = "You are an expert curriculum analyzer. Extract EVERY topic from syllabi with exact names and details. Return ONLY valid JSON."
    
    try:
        # Record request
        request_throttler.record_request('syllabus_analysis')
        
        raw = _run_async(_complete(system, prompt))
        data = json.loads(strip_json_fence(raw))
        
        # Merge with extracted topics if AI didn't find enough
        if len(data.get('topics', [])) < len(extracted_topics):
            logger.info(f"AI found {len(data.get('topics', []))} topics, manual extraction found {len(extracted_topics)}")
            # Use manual extraction as fallback
            if not data.get('topics'):
                data['topics'] = [{'name': t, 'difficulty': 'medium', 'estimated_hours': 3} for t in extracted_topics]
        
        # Store in cache
        if db:
            AICacheService.store_response(
                db,
                'syllabus_analysis',
                data,
                metadata={'subject': subject, 'grade': grade, 'topic_count': len(data.get('topics', []))},
                pdf_hash=pdf_hash,
                subject=subject,
                grade=grade
            )
        
        return data
    except Exception as exc:
        logger.warning("Syllabus analysis failed: %s, using manual extraction", exc)
        # Fallback: use manual extraction
        fallback_data = {
            "topics": [{'name': t, 'difficulty': 'medium', 'estimated_hours': 3, 'chapter': 'General'} for t in extracted_topics],
            "chapters": [],
            "total_topics": len(extracted_topics),
            "total_estimated_hours": len(extracted_topics) * 3,
            "total_marks": 100,
            "exam_pattern": "Standard examination"
        }
        
        # Store fallback in cache too
        if db:
            AICacheService.store_response(
                db,
                'syllabus_analysis',
                fallback_data,
                metadata={'subject': subject, 'grade': grade, 'fallback': True},
                pdf_hash=pdf_hash,
                subject=subject,
                grade=grade
            )
        
        return fallback_data


def _extract_topics_from_text(text: str) -> list[str]:
    """Extract topics from PDF text using pattern matching"""
    topics = []
    lines = text.split('\n')
    
    # Patterns that indicate a topic
    topic_patterns = [
        r'^\d+\.\s*(.+)$',  # 1. Topic name
        r'^[A-Z][a-z]+\s+\d+[:\.]?\s*(.+)$',  # Chapter 1: Topic
        r'^\(?[a-z]\)\s*(.+)$',  # (a) Topic
        r'^\(?[ivx]+\)\s*(.+)$',  # (i) Topic
        r'^[•\-\*]\s*(.+)$',  # • Topic or - Topic
        r'^Unit\s+\d+[:\.]?\s*(.+)$',  # Unit 1: Topic
        r'^Topic\s+\d+[:\.]?\s*(.+)$',  # Topic 1: Name
        r'^Section\s+\d+[:\.]?\s*(.+)$',  # Section 1: Name
    ]
    
    for line in lines:
        line = line.strip()
        if not line or len(line) < 5 or len(line) > 200:
            continue
        
        # Check if line matches any topic pattern
        for pattern in topic_patterns:
            match = re.match(pattern, line, re.IGNORECASE)
            if match:
                topic = match.group(1).strip()
                # Clean up the topic
                topic = re.sub(r'\s+', ' ', topic)
                topic = re.sub(r'[\.]+$', '', topic)
                
                # Filter out non-topic lines
                if (len(topic) > 10 and 
                    not topic.lower().startswith(('page', 'marks', 'total', 'note', 'reference')) and
                    topic not in topics):
                    topics.append(topic)
                break
    
    # If we found very few topics, try a more aggressive extraction
    if len(topics) < 5:
        for line in lines:
            line = line.strip()
            # Look for lines that are likely topic names (capitalized, reasonable length)
            if (line and 
                10 < len(line) < 150 and
                line[0].isupper() and
                not line.isupper() and  # Not all caps
                ':' not in line[:10] and  # Not a label
                line not in topics):
                topics.append(line)
    
    return topics[:50]  # Limit to 50 topics


def generate_roadmap_with_ai(performance_data: dict, syllabus_data: dict | None = None, syllabus_analysis: dict | None = None) -> str:
    syllabus_data = syllabus_data or {}
    syllabus_analysis = syllabus_analysis or {}
    
    # Build enhanced prompt with syllabus analysis
    chapters_info = ""
    if syllabus_analysis.get('chapters'):
        chapters_info = "\n\nSYLLABUS STRUCTURE:\n"
        for ch in syllabus_analysis['chapters'][:10]:
            chapters_info += f"- Chapter {ch.get('chapter_number', '?')}: {ch.get('title', 'Unknown')}\n"
            chapters_info += f"  Topics: {', '.join(ch.get('topics', [])[:5])}\n"
            chapters_info += f"  Difficulty: {ch.get('difficulty', 'medium')}, Est. Hours: {ch.get('estimated_hours', 8)}\n"
    
    daily_hours = syllabus_data.get('daily_hours', 2)
    completion_time = syllabus_data.get('completion_time', 'Not specified')
    
    prompt = f"""
Create a detailed, personalized learning roadmap in Markdown.

STUDENT PROFILE:
- Name: {syllabus_data.get('student_name', 'Student')}
- Class/Grade: {syllabus_data.get('grade_class', 'Not specified')}
- Subject: {syllabus_data.get('subject', 'Not specified')}
- Current Level: {syllabus_data.get('current_level', 'Intermediate')}
- Daily Study Hours: {daily_hours} hours
- Target Completion: {completion_time}
- Exam Date: {syllabus_data.get('exam_date', 'Not specified')}

{chapters_info}

LEARNING OBJECTIVES:
{', '.join(syllabus_analysis.get('learning_objectives', [])[:5])}

TOPICS TO COVER:
{syllabus_data.get('topics', 'Not provided')}

PERFORMANCE DATA:
{json.dumps(performance_data, ensure_ascii=False)[:1000]}

ROADMAP REQUIREMENTS:
1. Create a week-by-week, day-by-day study plan
2. Allocate {daily_hours} hours per day
3. Order topics by prerequisites and difficulty
4. Include specific milestones and checkpoints
5. Add revision schedules before exams
6. Prioritize exam-important topics
7. Adjust difficulty based on student's current level
8. Include practice quiz recommendations
9. Add progress tracking points

FORMAT:
Use clear Markdown with:
- Week headers (## Week 1: Topic Name)
- Day-wise breakdown (### Day 1-2: Subtopic)
- Time estimates for each section
- Milestone markers
- Practice checkpoints
- Revision schedules
"""
    
    system = (
        "You are an expert AI teacher and curriculum designer. Create detailed, personalized learning roadmaps "
        "with week-wise and day-wise breakdowns. Include specific time allocations, milestones, and practice points."
    )
    for attempt in range(2):
        try:
            logger.info("Roadmap AI request sent (attempt %s)", attempt + 1)
            text = _run_async(_complete_for_quiz(system, prompt))
            if text and text.strip():
                logger.info("Roadmap AI response received (%s chars)", len(text))
                return text.strip()
        except Exception as exc:
            logger.warning("Roadmap AI attempt %s failed: %s", attempt + 1, exc)

    logger.warning("Roadmap generation using local fallback template")
    return _build_fallback_roadmap(syllabus_data)


def get_fallback_response(user_message: str) -> str:
    text = (user_message or "").strip()
    if not text:
        return "Ask a question and I will break it down step by step."
    return (
        f"Let's work through **{text[:120]}**.\n\n"
        "1. Identify the main idea or unknown.\n"
        "2. Connect it to what you already know.\n"
        "3. Try one concrete example.\n"
        "4. Check whether the result makes sense.\n\n"
        "Send the exact problem, paragraph, or code sample and I can give a more specific walkthrough."
    )


def get_fallback_quiz(topic: str, num_questions: int = 5, difficulty: str = "medium", extracted_topics: list[str] | None = None, quiz_type: str = "mcq") -> dict:
    num_questions = max(1, min(int(num_questions or 5), 30))
    
    topics_list = extracted_topics if extracted_topics else [topic]
    questions = []
    
    for i in range(num_questions):
        current_topic = topics_list[i % len(topics_list)]
        
        # We define academic, conceptual question structures
        mcq_templates = [
            {
                "question_text": f"Which of the following best describes the primary conceptual definition or scientific mechanism of '{current_topic}'?",
                "question_type": "mcq",
                "option_a": f"The process by which its core principles interact to form a functional system",
                "option_b": "A purely random event that has no academic or logical explanation",
                "option_c": "A temporary state that cannot be measured, observed, or calculated",
                "option_d": "A phenomenon that only occurs under completely isolated conditions at absolute zero",
                "correct_answer": "A",
                "ideal_answer": "",
                "difficulty_tag": difficulty,
                "explanation": f"In academic study, '{current_topic}' is characterized by the interaction of its core principles to form a functional system or process.",
            },
            {
                "question_text": f"In analyzing '{current_topic}', which of the following represents a key parameter, reactant, or methodology required for validity?",
                "question_type": "mcq",
                "option_a": "Systematic observation and empirical variables specific to the topic",
                "option_b": "Relying on subjective bias and intuitive speculation",
                "option_c": "Disregarding established laws of nature and mathematical models",
                "option_d": "Falsifying data to match preconceived qualitative outcomes",
                "correct_answer": "A",
                "ideal_answer": "",
                "difficulty_tag": difficulty,
                "explanation": f"Understanding '{current_topic}' requires analyzing empirical variables and systematic observation to draw scientifically valid conclusions.",
            },
            {
                "question_text": f"What is a primary real-world application or structural importance of '{current_topic}' in its respective field?",
                "question_type": "mcq",
                "option_a": "It provides the essential foundational framework for analyzing related complex systems",
                "option_b": "It has no practical utility and remains entirely theoretical",
                "option_c": "It is used exclusively to test the limits of computing power",
                "option_d": "It isolates researchers from collaborating with other disciplines",
                "correct_answer": "A",
                "ideal_answer": "",
                "difficulty_tag": difficulty,
                "explanation": f"Mastering '{current_topic}' is crucial because it provides the foundational framework and concepts necessary to analyze more complex systems and phenomena.",
            }
        ]
        
        tf_templates = [
            {
                "question_text": f"True or False: A primary characteristic of '{current_topic}' is that it operates under structured principles and can be systematically analyzed.",
                "question_type": "true_false",
                "option_a": "True",
                "option_b": "False",
                "option_c": "",
                "option_d": "",
                "correct_answer": "A",
                "ideal_answer": "",
                "difficulty_tag": difficulty,
                "explanation": f"'{current_topic}' operates under consistent, structured principles and laws that make systematic analysis possible.",
            },
            {
                "question_text": f"True or False: In advanced research, '{current_topic}' is considered completely unrelated to other topics within the same subject area.",
                "question_type": "true_false",
                "option_a": "True",
                "option_b": "False",
                "option_c": "",
                "option_d": "",
                "correct_answer": "B",
                "ideal_answer": "",
                "difficulty_tag": difficulty,
                "explanation": f"'{current_topic}' shares strong relationships and conceptual links with other topics and chapters in the syllabus.",
            }
        ]
        
        sa_templates = [
            {
                "question_text": f"Explain the core concept of '{current_topic}', including its main characteristics, key mechanisms, and why it is significant to study.",
                "question_type": "short_answer",
                "option_a": "",
                "option_b": "",
                "option_c": "",
                "option_d": "",
                "correct_answer": "",
                "ideal_answer": f"To explain '{current_topic}', you should identify its core definition, describe its primary mechanisms or parts, and discuss its significance or real-world application. Key terms should include systemic structure, empirical variables, and foundational relationships.",
                "difficulty_tag": difficulty,
                "explanation": f"A comprehensive short answer on '{current_topic}' must address its definition, primary mechanisms, and overall significance.",
            }
        ]
        
        # Pick template based on requested quiz type
        selected_type = quiz_type.lower()
        if selected_type == "mixed":
            # Rotate types for mixed
            type_idx = i % 3
            if type_idx == 0:
                selected_type = "mcq"
            elif type_idx == 1:
                selected_type = "true_false"
            else:
                selected_type = "short_answer"
                
        if selected_type == "true_false":
            template = dict(tf_templates[i % len(tf_templates)])
        elif selected_type == "short_answer":
            template = dict(sa_templates[i % len(sa_templates)])
        else:
            template = dict(mcq_templates[i % len(mcq_templates)])
            
        if i >= 3:
            template["question_text"] = f"{template['question_text']} (Part {i // 3 + 1})"
            
        questions.append(template)
        
    return {
        "title": f"Practice Quiz: {topic.replace('PDF: ', '').replace('.pdf', '').title()}",
        "description": f"A {difficulty} practice quiz covering key sections including: {', '.join(topics_list[:3])}.",
        "questions": questions,
    }


def generate_quiz_completion_feedback(
    subject: str,
    topic: str | None,
    score: float,
    correct: int,
    total: int,
    weak_subtopics: list[str] | None = None,
    session_difficulty: str | None = None,
    is_adaptive: bool = False,
) -> str:
    """Generate personalized Helena tutor feedback after quiz completion."""
    topic_str = topic or subject
    weak_str = ", ".join(weak_subtopics[:5]) if weak_subtopics else "none identified yet"
    adaptive_note = ""
    if is_adaptive and session_difficulty:
        adaptive_note = f" Adaptive session ended at **{session_difficulty}** difficulty."

    prompt = (
        f"You are Helena, a warm and expert AI tutor. A student just finished a quiz.\n"
        f"Subject: {subject}\n"
        f"Topic: {topic_str}\n"
        f"Score: {score}% ({correct}/{total} correct)\n"
        f"Weak subtopics from wrong answers: {weak_str}\n"
        f"{adaptive_note}\n\n"
        f"Write 3-4 sentences of personalized, encouraging feedback. "
        f"Reference their score, name specific weak areas to review, and suggest one concrete next step "
        f"(e.g. retake quiz on weak topic, ask Helena to explain a concept). "
        f"Do NOT use generic study-habit advice. Be specific to {topic_str}."
    )
    try:
        raw = _run_async(_complete(TUTOR_SYSTEM_PROMPT, prompt))
        if raw and raw.strip():
            return raw.strip()
    except Exception as exc:
        logger.warning("Quiz completion feedback AI failed: %s", exc)

    if score >= 80:
        return (
            f"Excellent work on {topic_str}! You scored {score}% — "
            f"you're showing strong mastery. "
            + (f"Review {weak_str} briefly, then try a harder quiz." if weak_subtopics else "Keep challenging yourself with harder questions.")
        )
    if score >= 50:
        return (
            f"Good effort on {topic_str} ({score}%). "
            + (f"Focus on revising: {weak_str}. " if weak_subtopics else "")
            + "Ask me to explain any concept you missed, then retake the quiz."
        )
    return (
        f"Don't worry — {topic_str} takes practice. You scored {score}%. "
        + (f"Let's work on: {weak_str}. " if weak_subtopics else "")
        + "I can walk you through each wrong answer step by step."
    )


def evaluate_short_answer_with_ai(
    question_text: str,
    ideal_answer: str,
    student_answer: str,
    difficulty_tag: str = "medium"
) -> dict:
    """Use AI to grade and evaluate a student's short answer response."""
    from app.services.chat_prompts import SHORT_ANSWER_EVALUATION_PROMPT
    prompt = SHORT_ANSWER_EVALUATION_PROMPT.format(
        question_text=question_text,
        ideal_answer=ideal_answer,
        student_answer=student_answer or "[Empty response]",
        difficulty_tag=difficulty_tag
    )
    
    try:
        raw = _run_async(_complete(
            "You are Helena, the intelligent AI tutor. Evaluate academic short answers as JSON only.",
            prompt
        ))
        data = json.loads(strip_json_fence(raw))
        if isinstance(data, dict) and "is_correct" in data and "feedback" in data:
            return data
        raise ValueError("Invalid grading JSON structure")
    except Exception as exc:
        logger.warning("Short answer AI evaluation failed: %s, using fallback", exc)
        # Fallback evaluation: simple keyword checks
        is_correct = False
        student_lower = (student_answer or "").lower().strip()
        
        # Check if student wrote a reasonable length answer
        if len(student_lower) > 10:
            ideal_words = set(re.findall(r'\b\w{4,}\b', ideal_answer.lower()))
            student_words = set(re.findall(r'\b\w{4,}\b', student_lower))
            overlap = ideal_words.intersection(student_words)
            if len(overlap) >= 2:
                is_correct = True
                
        feedback = (
            f"Helena here! I've reviewed your answer. "
            f"{'Excellent job! You have captured the main ideas.' if is_correct else 'You are on the right track, but we missed a few core components.'}\n\n"
            f"Here is the ideal reference concept to help you study:\n"
            f"> {ideal_answer}\n\n"
            f"Keep practicing! Every attempt is a step closer to mastery."
        )
        return {
            "is_correct": is_correct,
            "feedback": feedback
        }


def _build_fallback_roadmap(syllabus_data: dict | None = None) -> str:
    data = syllabus_data or {}
    subject = data.get("subject") or "your subject"
    topics_raw = data.get("topics") or "Core concepts"
    topics = [item.strip() for item in re.split(r"[,;\n]+", topics_raw) if item.strip()]
    topics = topics[:10] or ["Core concepts"]
    lines = [
        f"# Learning Roadmap: {subject}",
        "",
        "## 1. Topic Sequence",
    ]
    for index, topic in enumerate(topics, start=1):
        lines.append(f"{index}. **{topic}** - learn the definitions, work through examples, then solve practice questions.")
    lines.extend(
        [
            "",
            "## 2. Weekly Plan",
            "- Week 1: Build foundations and collect notes for the first topics.",
            "- Week 2: Practice medium questions and fix weak points.",
            "- Week 3: Mix topics together and review mistakes.",
            "- Week 4: Take a timed practice quiz and revise the hardest areas.",
            "",
            "## 3. Checkpoints",
            "- After each topic, explain it in your own words.",
            "- Complete at least five practice questions.",
            "- Ask Helena to review any step that feels unclear.",
        ]
    )
    return "\n".join(lines)
