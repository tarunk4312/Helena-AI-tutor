import os
from dotenv import load_dotenv
from pathlib import Path
from pydantic import BaseModel

dotenv_path = Path(__file__).resolve().parent.parent / '.env'
load_dotenv(dotenv_path=dotenv_path, override=True)


def _get_bool(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def _get_csv(name: str, default: list[str]) -> list[str]:
    value = os.getenv(name)
    if not value:
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseModel):
    ENV: str = os.getenv("ENV", "development").strip().lower()
    SECRET_KEY: str = os.getenv("SECRET_KEY", "fallback-secret-key").strip()
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256").strip()
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440").strip()
    )
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./ai_tutor.db").strip()
    
    # Chat model routing. AI_PROVIDER can be: auto, openai, gemini, anthropic,
    # ollama, or demo. "auto" selects the first configured cloud provider.
    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "auto").strip().lower()
    AI_MODEL: str = os.getenv("AI_MODEL", "").strip()
    AI_TIMEOUT_SECONDS: float = float(os.getenv("AI_TIMEOUT_SECONDS", "90").strip())
    QUIZ_AI_TIMEOUT_SECONDS: float = float(
        os.getenv("QUIZ_AI_TIMEOUT_SECONDS", os.getenv("AI_TIMEOUT_SECONDS", "90")).strip()
    )
    AI_MAX_OUTPUT_TOKENS: int = int(os.getenv("AI_MAX_OUTPUT_TOKENS", "4096").strip())
    AI_TEMPERATURE: float = float(os.getenv("AI_TEMPERATURE", "0.68").strip())
    AI_MAX_CONTEXT_MESSAGES: int = int(os.getenv("AI_MAX_CONTEXT_MESSAGES", "28").strip())
    AI_CACHE_TTL_SECONDS: int = int(os.getenv("AI_CACHE_TTL_SECONDS", "300").strip())
    AI_CACHE_MAX_ITEMS: int = int(os.getenv("AI_CACHE_MAX_ITEMS", "256").strip())

    # Gemini Configuration
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash").strip()
    GEMINI_TIMEOUT_SECONDS: float = float(
        os.getenv("GEMINI_TIMEOUT_SECONDS", "30").strip()
    )
    
    # OpenAI / OpenAI-compatible Configuration
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
    OPENAI_TIMEOUT_SECONDS: float = float(
        os.getenv("OPENAI_TIMEOUT_SECONDS", "20").strip()
    )

    # Anthropic Configuration
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "").strip()
    ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest").strip()

    # Ollama Configuration
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip().rstrip("/")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.1").strip()
    
    # Vector Database
    CHROMA_PERSIST_DIRECTORY: str = os.getenv("CHROMA_PERSIST_DIRECTORY", "./chroma_db").strip()
    
    CORS_ORIGINS: list[str] = _get_csv(
        "CORS_ORIGINS",
        [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "null",
        ],
    )
    SERVE_FRONTEND: bool = _get_bool("SERVE_FRONTEND")


settings = Settings()
