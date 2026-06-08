"""Caching service to minimize database queries and API calls."""

import json
import logging
from typing import Optional, Any, Callable
from functools import wraps
from datetime import datetime, timedelta

logger = logging.getLogger("ai-tutor")

# In-memory cache (for production, use Redis)
_cache = {}
_cache_timestamps = {}

# Cache TTL settings (in seconds)
CACHE_TTL = {
    "roadmap": 3600,  # 1 hour
    "roadmap_list": 300,  # 5 minutes
    "quiz": 86400,  # 24 hours
    "timetable": 1800,  # 30 minutes
    "student_profile": 600,  # 10 minutes
    "reminders": 300,  # 5 minutes
    "pdf_topics": 86400,  # 24 hours (increased to reduce API costs and prevent Too Many Requests)
}


def get_cache_key(prefix: str, *args) -> str:
    """Generate cache key from prefix and arguments."""
    key_parts = [str(prefix)] + [str(arg) for arg in args]
    return ":".join(key_parts)


def set_cache(key: str, value: Any, ttl: int = 3600):
    """Store value in cache with TTL."""
    _cache[key] = value
    _cache_timestamps[key] = datetime.utcnow() + timedelta(seconds=ttl)
    logger.debug(f"Cache SET: {key} (TTL: {ttl}s)")


def get_cache(key: str) -> Optional[Any]:
    """Retrieve value from cache if not expired."""
    if key not in _cache:
        return None
    
    # Check if expired
    if datetime.utcnow() > _cache_timestamps.get(key, datetime.utcnow()):
        del _cache[key]
        del _cache_timestamps[key]
        logger.debug(f"Cache EXPIRED: {key}")
        return None
    
    logger.debug(f"Cache HIT: {key}")
    return _cache[key]


def delete_cache(key: str):
    """Remove specific key from cache."""
    if key in _cache:
        del _cache[key]
        del _cache_timestamps[key]
        logger.debug(f"Cache DELETE: {key}")


def clear_cache_pattern(pattern: str):
    """Clear all cache keys matching pattern."""
    keys_to_delete = [k for k in _cache.keys() if pattern in k]
    for key in keys_to_delete:
        delete_cache(key)
    logger.debug(f"Cache CLEAR pattern: {pattern} ({len(keys_to_delete)} keys)")


def cache_result(cache_type: str, ttl: Optional[int] = None):
    """Decorator to cache function results."""
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key from function name and arguments
            cache_key = get_cache_key(cache_type, func.__name__, *args)
            
            # Try to get from cache
            cached_value = get_cache(cache_key)
            if cached_value is not None:
                return cached_value
            
            # Execute function
            result = func(*args, **kwargs)
            
            # Store in cache
            cache_ttl = ttl or CACHE_TTL.get(cache_type, 3600)
            set_cache(cache_key, result, cache_ttl)
            
            return result
        return wrapper
    return decorator


# Roadmap caching functions
def cache_roadmap(user_id: int, roadmap_id: int, data: dict):
    """Cache roadmap data."""
    key = get_cache_key("roadmap", user_id, roadmap_id)
    set_cache(key, data, CACHE_TTL["roadmap"])


def get_cached_roadmap(user_id: int, roadmap_id: int) -> Optional[dict]:
    """Get cached roadmap data."""
    key = get_cache_key("roadmap", user_id, roadmap_id)
    return get_cache(key)


def invalidate_roadmap(user_id: int, roadmap_id: int):
    """Invalidate roadmap cache when updated."""
    key = get_cache_key("roadmap", user_id, roadmap_id)
    delete_cache(key)
    # Also clear roadmap list cache
    list_key = get_cache_key("roadmap_list", user_id)
    delete_cache(list_key)


# Quiz caching functions
def cache_quiz(topic: str, num_questions: int, difficulty: str, data: dict):
    """Cache generated quiz."""
    key = get_cache_key("quiz", topic, num_questions, difficulty)
    set_cache(key, data, CACHE_TTL["quiz"])


def get_cached_quiz(topic: str, num_questions: int, difficulty: str) -> Optional[dict]:
    """Get cached quiz."""
    key = get_cache_key("quiz", topic, num_questions, difficulty)
    return get_cache(key)


# PDF Topics caching functions
def cache_pdf_topics(content_hash: str, data: dict):
    """Cache extracted PDF topics/structure."""
    key = get_cache_key("pdf_topics", content_hash)
    set_cache(key, data, CACHE_TTL["pdf_topics"])


def get_cached_pdf_topics(content_hash: str) -> Optional[dict]:
    """Get cached PDF topics/structure."""
    key = get_cache_key("pdf_topics", content_hash)
    return get_cache(key)


# Timetable caching functions
def cache_timetable(user_id: int, date: str, data: dict):
    """Cache timetable data."""
    key = get_cache_key("timetable", user_id, date)
    set_cache(key, data, CACHE_TTL["timetable"])


def get_cached_timetable(user_id: int, date: str) -> Optional[dict]:
    """Get cached timetable."""
    key = get_cache_key("timetable", user_id, date)
    return get_cache(key)


def invalidate_timetable(user_id: int):
    """Invalidate all timetables for user."""
    clear_cache_pattern(f"timetable:{user_id}")


# Student profile caching
def cache_student_profile(user_id: int, data: dict):
    """Cache student intelligence profile."""
    key = get_cache_key("student_profile", user_id)
    set_cache(key, data, CACHE_TTL["student_profile"])


def get_cached_student_profile(user_id: int) -> Optional[dict]:
    """Get cached student profile."""
    key = get_cache_key("student_profile", user_id)
    return get_cache(key)


def invalidate_student_profile(user_id: int):
    """Invalidate student profile cache."""
    key = get_cache_key("student_profile", user_id)
    delete_cache(key)


# Cache statistics
def get_cache_stats() -> dict:
    """Get cache statistics."""
    total_keys = len(_cache)
    expired_keys = sum(1 for k, ts in _cache_timestamps.items() if datetime.utcnow() > ts)
    
    return {
        "total_keys": total_keys,
        "active_keys": total_keys - expired_keys,
        "expired_keys": expired_keys,
        "cache_types": {
            "roadmap": len([k for k in _cache.keys() if k.startswith("roadmap:")]),
            "quiz": len([k for k in _cache.keys() if k.startswith("quiz:")]),
            "timetable": len([k for k in _cache.keys() if k.startswith("timetable:")]),
            "student_profile": len([k for k in _cache.keys() if k.startswith("student_profile:")]),
        }
    }
