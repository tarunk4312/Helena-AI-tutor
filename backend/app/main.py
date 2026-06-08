from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from app.config import settings
from app.database import init_db
from app.routes import auth, chat, quiz, progress, settings as settings_router
from app.routes import helena as helena_router
from app.routes import multi_roadmap
from app.middleware.rate_limiter import limiter, rate_limit_exceeded_handler
import time
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("backend.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("ai-tutor")
logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.SECRET_KEY == "fallback-secret-key":
        logger.warning(
            "SECRET_KEY is using the default value. Set a strong SECRET_KEY in .env for production."
        )
    init_db()
    yield


app = FastAPI(
    title="Helena AI Platform API",
    description="An intelligent tutoring and learning management system powered by Helena AI",
    version="2.0.0",
    lifespan=lifespan
)

# Add rate limiter state
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# CORS: allow localhost on any port (frontend :3000, :8000, Live Server, etc.)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security Headers Middleware
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    
    # Standard Security Headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    if settings.ENV == "production":
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
    # Only apply CSP to HTML pages (not JSON API responses)
    if "text/html" in (response.headers.get("content-type") or ""):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com; "
            "font-src 'self' https://fonts.gstatic.com https://cdnjs.cloudflare.com data:; "
            "img-src 'self' data: https:; "
            "connect-src 'self' http://localhost:8000 http://127.0.0.1:8000 "
            "http://localhost:3000 http://127.0.0.1:3000"
        )
    
    # Performance Header
    response.headers["X-Process-Time"] = str(process_time)
    if settings.ENV != "production" and (
        request.url.path == "/" or request.url.path.endswith((".html", ".js", ".css"))
    ):
        response.headers["Cache-Control"] = "no-store"
    
    # Log Request
    logger.info(f"{request.method} {request.url.path} - {response.status_code} - {process_time:.4f}s")
    
    return response

# Routes
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(quiz.router)
app.include_router(progress.router)
app.include_router(settings_router.router)
app.include_router(helena_router.router)
app.include_router(multi_roadmap.router)

frontend_dir = Path(__file__).resolve().parents[2] / "frontend"


if not settings.SERVE_FRONTEND:
    @app.get("/")
    def root():
        return {
            "message": "Helena AI Platform API is running",
            "version": "2.0.0",
            "docs": "/docs"
        }


@app.get("/api/status")
def api_status():
    return {
        "message": "Helena AI Platform API is running",
        "version": "2.0.0",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


if settings.SERVE_FRONTEND and frontend_dir.exists():
    # Mount last so /api/* routes are matched first
    app.mount(
        "/",
        StaticFiles(directory=str(frontend_dir), html=True),
        name="frontend",
    )
elif settings.SERVE_FRONTEND:
    logger.warning("SERVE_FRONTEND=true but frontend folder not found at %s", frontend_dir)
