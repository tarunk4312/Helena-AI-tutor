"""Rate limiting middleware for API protection."""
from fastapi import Request, HTTPException
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from starlette.responses import JSONResponse
import logging

logger = logging.getLogger("ai-tutor")

# Create limiter instance
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["200 per hour"],
    storage_uri="memory://",
    headers_enabled=False,
)


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Custom handler for rate limit exceeded errors."""
    logger.warning(f"Rate limit exceeded for {get_remote_address(request)}")
    return JSONResponse(
        status_code=429,
        content={
            "detail": "Too many requests. Please slow down and try again later.",
            "retry_after": exc.detail
        },
        headers={"Retry-After": str(exc.detail)}
    )


# Rate limit decorators for different endpoints
def chat_rate_limit():
    """Rate limit for chat endpoints - 30 messages per minute."""
    return limiter.limit("30/minute")


def quiz_rate_limit():
    """Rate limit for quiz generation - 10 per minute."""
    return limiter.limit("10/minute")


def auth_rate_limit():
    """Rate limit for authentication - 5 attempts per minute."""
    return limiter.limit("5/minute")


def general_rate_limit():
    """General rate limit for other endpoints - 60 per minute."""
    return limiter.limit("60/minute")
