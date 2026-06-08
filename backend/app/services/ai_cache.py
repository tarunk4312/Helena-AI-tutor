"""
AI Response Caching System
Prevents repeated API calls by caching AI-generated content
"""

import hashlib
import json
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import Column, Integer, String, Text, DateTime, Index
from app.database import Base
from app.utils.time import utc_now

logger = logging.getLogger("ai-tutor")


class AICache(Base):
    """Store AI-generated responses to prevent repeated API calls"""
    __tablename__ = "ai_cache"

    id = Column(Integer, primary_key=True, index=True)
    cache_key = Column(String(64), unique=True, nullable=False, index=True)
    cache_type = Column(String(50), nullable=False, index=True)  # quiz, roadmap, analysis, syllabus
    request_hash = Column(String(64), nullable=False)
    response_data = Column(Text, nullable=False)
    metadata_json = Column(Text, nullable=True)
    hit_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=utc_now)
    last_accessed_at = Column(DateTime, default=utc_now)
    expires_at = Column(DateTime, nullable=True)
    
    __table_args__ = (
        Index('idx_cache_type_key', 'cache_type', 'cache_key'),
        Index('idx_expires_at', 'expires_at'),
    )


class AICacheService:
    """Service for managing AI response cache"""
    
    # Cache TTL (Time To Live) in seconds
    CACHE_TTL = {
        'syllabus_analysis': 7 * 24 * 3600,  # 7 days - syllabus rarely changes
        'quiz': 24 * 3600,  # 1 day - quizzes can be reused
        'roadmap': 7 * 24 * 3600,  # 7 days - roadmaps are stable
        'analysis': 3600,  # 1 hour - analysis can change
        'pdf_content': 30 * 24 * 3600,  # 30 days - PDF content doesn't change
    }
    
    @staticmethod
    def generate_cache_key(cache_type: str, **params) -> str:
        """Generate a unique cache key from parameters"""
        # Sort params for consistent hashing
        sorted_params = sorted(params.items())
        param_str = json.dumps(sorted_params, sort_keys=True)
        hash_obj = hashlib.sha256(f"{cache_type}:{param_str}".encode())
        return hash_obj.hexdigest()
    
    @staticmethod
    def get_cached_response(
        db: Session,
        cache_type: str,
        **params
    ) -> Optional[Dict[str, Any]]:
        """Get cached AI response if available and not expired"""
        cache_key = AICacheService.generate_cache_key(cache_type, **params)
        
        try:
            cache_entry = db.query(AICache).filter(
                AICache.cache_key == cache_key,
                AICache.cache_type == cache_type
            ).first()
            
            if not cache_entry:
                logger.debug(f"Cache miss for {cache_type}: {cache_key[:16]}...")
                return None
            
            # Check if expired
            if cache_entry.expires_at and cache_entry.expires_at < utc_now():
                logger.debug(f"Cache expired for {cache_type}: {cache_key[:16]}...")
                db.delete(cache_entry)
                db.commit()
                return None
            
            # Update access stats
            cache_entry.hit_count += 1
            cache_entry.last_accessed_at = utc_now()
            db.commit()
            
            logger.info(f"Cache hit for {cache_type}: {cache_key[:16]}... (hits: {cache_entry.hit_count})")
            
            # Parse and return cached data
            response_data = json.loads(cache_entry.response_data)
            return response_data
            
        except Exception as e:
            logger.error(f"Error retrieving cache: {e}")
            return None
    
    @staticmethod
    def store_response(
        db: Session,
        cache_type: str,
        response_data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
        **params
    ) -> bool:
        """Store AI response in cache"""
        cache_key = AICacheService.generate_cache_key(cache_type, **params)
        
        try:
            # Calculate expiration
            ttl = AICacheService.CACHE_TTL.get(cache_type, 3600)
            expires_at = utc_now() + timedelta(seconds=ttl)
            
            # Create request hash for deduplication
            param_str = json.dumps(sorted(params.items()), sort_keys=True)
            request_hash = hashlib.sha256(param_str.encode()).hexdigest()
            
            # Check if entry exists
            existing = db.query(AICache).filter(
                AICache.cache_key == cache_key
            ).first()
            
            if existing:
                # Update existing entry
                existing.response_data = json.dumps(response_data, ensure_ascii=False)
                existing.metadata_json = json.dumps(metadata, ensure_ascii=False) if metadata else None
                existing.last_accessed_at = utc_now()
                existing.expires_at = expires_at
                logger.info(f"Updated cache for {cache_type}: {cache_key[:16]}...")
            else:
                # Create new entry
                cache_entry = AICache(
                    cache_key=cache_key,
                    cache_type=cache_type,
                    request_hash=request_hash,
                    response_data=json.dumps(response_data, ensure_ascii=False),
                    metadata_json=json.dumps(metadata, ensure_ascii=False) if metadata else None,
                    expires_at=expires_at
                )
                db.add(cache_entry)
                logger.info(f"Stored cache for {cache_type}: {cache_key[:16]}... (TTL: {ttl}s)")
            
            db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Error storing cache: {e}")
            db.rollback()
            return False
    
    @staticmethod
    def invalidate_cache(
        db: Session,
        cache_type: Optional[str] = None,
        **params
    ) -> int:
        """Invalidate cache entries"""
        try:
            query = db.query(AICache)
            
            if cache_type:
                query = query.filter(AICache.cache_type == cache_type)
            
            if params:
                cache_key = AICacheService.generate_cache_key(cache_type or 'unknown', **params)
                query = query.filter(AICache.cache_key == cache_key)
            
            count = query.delete()
            db.commit()
            
            logger.info(f"Invalidated {count} cache entries")
            return count
            
        except Exception as e:
            logger.error(f"Error invalidating cache: {e}")
            db.rollback()
            return 0
    
    @staticmethod
    def cleanup_expired(db: Session) -> int:
        """Remove expired cache entries"""
        try:
            count = db.query(AICache).filter(
                AICache.expires_at < utc_now()
            ).delete()
            db.commit()
            
            if count > 0:
                logger.info(f"Cleaned up {count} expired cache entries")
            
            return count
            
        except Exception as e:
            logger.error(f"Error cleaning up cache: {e}")
            db.rollback()
            return 0
    
    @staticmethod
    def get_cache_stats(db: Session) -> Dict[str, Any]:
        """Get cache statistics"""
        try:
            from sqlalchemy import func
            
            stats = db.query(
                AICache.cache_type,
                func.count(AICache.id).label('count'),
                func.sum(AICache.hit_count).label('total_hits'),
                func.avg(AICache.hit_count).label('avg_hits')
            ).group_by(AICache.cache_type).all()
            
            return {
                'cache_types': [
                    {
                        'type': stat.cache_type,
                        'entries': stat.count,
                        'total_hits': stat.total_hits or 0,
                        'avg_hits': round(stat.avg_hits or 0, 2)
                    }
                    for stat in stats
                ],
                'total_entries': sum(s.count for s in stats),
                'total_hits': sum(s.total_hits or 0 for s in stats)
            }
            
        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {'cache_types': [], 'total_entries': 0, 'total_hits': 0}


# Request throttling decorator
class RequestThrottler:
    """Throttle API requests to prevent rate limiting"""
    
    def __init__(self):
        self.last_request_time = {}
        self.request_counts = {}
        self.min_interval = 1.0  # Minimum 1 second between requests
        self.max_requests_per_minute = 15  # Max 15 requests per minute
    
    def can_make_request(self, key: str = 'default') -> tuple[bool, float]:
        """Check if request can be made, return (allowed, wait_time)"""
        import time
        current_time = time.time()
        
        # Check minimum interval
        last_time = self.last_request_time.get(key, 0)
        time_since_last = current_time - last_time
        
        if time_since_last < self.min_interval:
            wait_time = self.min_interval - time_since_last
            return False, wait_time
        
        # Check requests per minute
        minute_ago = current_time - 60
        if key not in self.request_counts:
            self.request_counts[key] = []
        
        # Clean old requests
        self.request_counts[key] = [
            t for t in self.request_counts[key] if t > minute_ago
        ]
        
        if len(self.request_counts[key]) >= self.max_requests_per_minute:
            oldest_request = min(self.request_counts[key])
            wait_time = 60 - (current_time - oldest_request)
            return False, wait_time
        
        return True, 0.0
    
    def record_request(self, key: str = 'default'):
        """Record that a request was made"""
        import time
        current_time = time.time()
        self.last_request_time[key] = current_time
        
        if key not in self.request_counts:
            self.request_counts[key] = []
        self.request_counts[key].append(current_time)


# Global throttler instance
request_throttler = RequestThrottler()
