"""Input validation and sanitization utilities."""
import re
from typing import Optional
import logging

logger = logging.getLogger("ai-tutor")


def sanitize_text_input(text: str, max_length: int = 8000) -> str:
    """
    Sanitize user text input to prevent injection attacks and excessive length.
    
    Args:
        text: Raw user input
        max_length: Maximum allowed length
    
    Returns:
        Sanitized text
    """
    if not text:
        return ""
    
    # Trim to max length
    text = text[:max_length]
    
    # Remove null bytes
    text = text.replace('\x00', '')
    
    # Normalize whitespace (but preserve newlines for formatting)
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)  # Max 2 consecutive newlines
    
    # Strip leading/trailing whitespace
    text = text.strip()
    
    return text


def validate_topic(topic: str) -> tuple[bool, Optional[str]]:
    """
    Validate quiz/roadmap topic input.
    
    Returns:
        (is_valid, error_message)
    """
    if not topic or not topic.strip():
        return False, "Topic cannot be empty"
    
    topic = topic.strip()
    
    if len(topic) < 2:
        return False, "Topic must be at least 2 characters"
    
    if len(topic) > 200:
        return False, "Topic must be less than 200 characters"
    
    # Check for suspicious patterns (potential injection attempts)
    suspicious_patterns = [
        r'<script',
        r'javascript:',
        r'onerror=',
        r'onclick=',
        r'eval\(',
        r'exec\(',
    ]
    
    for pattern in suspicious_patterns:
        if re.search(pattern, topic, re.IGNORECASE):
            logger.warning(f"Suspicious pattern detected in topic: {pattern}")
            return False, "Invalid characters in topic"
    
    return True, None


def validate_difficulty(difficulty: str) -> tuple[bool, Optional[str]]:
    """Validate quiz difficulty level."""
    valid_difficulties = ['easy', 'medium', 'hard']
    
    if difficulty.lower() not in valid_difficulties:
        return False, f"Difficulty must be one of: {', '.join(valid_difficulties)}"
    
    return True, None


def validate_num_questions(num: int) -> tuple[bool, Optional[str]]:
    """Validate number of quiz questions."""
    if num < 1:
        return False, "Number of questions must be at least 1"
    
    if num > 20:
        return False, "Number of questions cannot exceed 20"
    
    return True, None


def validate_email(email: str) -> tuple[bool, Optional[str]]:
    """Validate email format."""
    if not email or not email.strip():
        return False, "Email cannot be empty"
    
    email = email.strip().lower()
    
    # Basic email regex
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    
    if not re.match(email_pattern, email):
        return False, "Invalid email format"
    
    if len(email) > 254:  # RFC 5321
        return False, "Email is too long"
    
    return True, None


def validate_username(username: str) -> tuple[bool, Optional[str]]:
    """Validate username format."""
    if not username or not username.strip():
        return False, "Username cannot be empty"
    
    username = username.strip()
    
    if len(username) < 3:
        return False, "Username must be at least 3 characters"
    
    if len(username) > 50:
        return False, "Username must be less than 50 characters"
    
    # Allow alphanumeric, underscore, hyphen
    if not re.match(r'^[a-zA-Z0-9_-]+$', username):
        return False, "Username can only contain letters, numbers, underscore, and hyphen"
    
    return True, None


def validate_password(password: str) -> tuple[bool, Optional[str]]:
    """Validate password strength."""
    if not password:
        return False, "Password cannot be empty"
    
    if len(password) < 6:
        return False, "Password must be at least 6 characters"
    
    if len(password) > 128:
        return False, "Password is too long"
    
    # Check for at least one letter and one number (basic strength)
    has_letter = re.search(r'[a-zA-Z]', password)
    has_number = re.search(r'[0-9]', password)
    
    if not (has_letter and has_number):
        return False, "Password must contain at least one letter and one number"
    
    return True, None


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to prevent directory traversal and other attacks.
    
    Args:
        filename: Original filename
    
    Returns:
        Safe filename
    """
    if not filename:
        return "unnamed_file"
    
    # Remove path components
    filename = filename.split('/')[-1].split('\\')[-1]
    
    # Remove dangerous characters
    filename = re.sub(r'[^\w\s.-]', '', filename)
    
    # Limit length
    if len(filename) > 255:
        name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
        filename = name[:250] + ('.' + ext if ext else '')
    
    return filename or "unnamed_file"


def validate_file_size(file_size: int, max_size_mb: int = 10) -> tuple[bool, Optional[str]]:
    """
    Validate uploaded file size.
    
    Args:
        file_size: File size in bytes
        max_size_mb: Maximum allowed size in MB
    
    Returns:
        (is_valid, error_message)
    """
    max_bytes = max_size_mb * 1024 * 1024
    
    if file_size > max_bytes:
        return False, f"File size exceeds {max_size_mb}MB limit"
    
    if file_size == 0:
        return False, "File is empty"
    
    return True, None


def validate_pdf_file(filename: str) -> tuple[bool, Optional[str]]:
    """Validate PDF file extension."""
    if not filename:
        return False, "Filename is required"
    
    if not filename.lower().endswith('.pdf'):
        return False, "Only PDF files are allowed"
    
    return True, None
