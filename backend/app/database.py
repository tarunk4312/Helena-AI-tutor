import os
import platform

# Python 3.14 on Windows can hang inside platform.machine() while querying WMI.
# SQLAlchemy calls that function at import time, so make it deterministic first.
if os.name == "nt":
    platform.machine = lambda: os.getenv("PROCESSOR_ARCHITECTURE", "AMD64")

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _sqlite_add_column_if_missing(table_name: str, column_name: str, column_type: str):
    with engine.begin() as connection:
        existing_columns = [row[1] for row in connection.execute(
            text(f"PRAGMA table_info({table_name})")
        ).all()]
        if column_name not in existing_columns:
            connection.execute(
                text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")
            )


def _apply_sqlite_migrations():
    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as connection:
        connection.execute(text("PRAGMA journal_mode=WAL"))
        connection.execute(text("PRAGMA busy_timeout=30000"))

    _sqlite_add_column_if_missing("roadmaps", "completion_time", "TEXT")
    _sqlite_add_column_if_missing("roadmaps", "class_grade", "TEXT")
    _sqlite_add_column_if_missing("quizzes", "user_id", "INTEGER")
    _sqlite_add_column_if_missing("conversations", "session_id", "TEXT")
    _sqlite_add_column_if_missing("conversations", "provider", "TEXT")
    _sqlite_add_column_if_missing("conversations", "model", "TEXT")
    _sqlite_add_column_if_missing("conversations", "archived", "BOOLEAN DEFAULT 0")
    _sqlite_add_column_if_missing("messages", "prompt_tokens", "INTEGER DEFAULT 0")
    _sqlite_add_column_if_missing("messages", "completion_tokens", "INTEGER DEFAULT 0")
    _sqlite_add_column_if_missing("messages", "provider", "TEXT")
    _sqlite_add_column_if_missing("messages", "model", "TEXT")
    _sqlite_add_column_if_missing("messages", "latency_ms", "INTEGER")
    _sqlite_add_column_if_missing("messages", "error", "TEXT")
    _sqlite_add_column_if_missing("messages", "message_metadata", "TEXT")
    # Student intelligence tables (added in v3)
    _sqlite_add_column_if_missing("student_profiles", "learning_style", "TEXT DEFAULT 'balanced'")
    _sqlite_add_column_if_missing("student_profiles", "difficulty_preference", "TEXT DEFAULT 'medium'")
    _sqlite_add_column_if_missing("student_profiles", "last_helena_message", "TEXT")
    
    # Adaptive Quiz System tables columns (added in v4)
    _sqlite_add_column_if_missing("quizzes", "class_grade", "TEXT")
    _sqlite_add_column_if_missing("quizzes", "quiz_type", "TEXT DEFAULT 'mcq'")
    _sqlite_add_column_if_missing("quiz_questions", "question_type", "TEXT DEFAULT 'mcq'")
    _sqlite_add_column_if_missing("quiz_questions", "ideal_answer", "TEXT")
    _sqlite_add_column_if_missing("quiz_questions", "difficulty_tag", "TEXT")
    _sqlite_add_column_if_missing("quiz_answers", "text_answer", "TEXT")
    # Adaptive quiz v5
    _sqlite_add_column_if_missing("quizzes", "topic", "TEXT")
    _sqlite_add_column_if_missing("quiz_questions", "subtopic_tag", "TEXT")
    _sqlite_add_column_if_missing("quiz_attempts", "session_difficulty", "TEXT DEFAULT 'medium'")
    _sqlite_add_column_if_missing("quiz_attempts", "consecutive_correct", "INTEGER DEFAULT 0")
    _sqlite_add_column_if_missing("quiz_attempts", "consecutive_wrong", "INTEGER DEFAULT 0")

    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE IF NOT EXISTS chat_activities ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "user_id INTEGER NOT NULL, "
                "subject VARCHAR(100) NOT NULL, "
                "topic VARCHAR(200) NOT NULL, "
                "message_count INTEGER DEFAULT 0, "
                "first_asked_at DATETIME, "
                "last_asked_at DATETIME, "
                "FOREIGN KEY(user_id) REFERENCES users(id), "
                "UNIQUE(user_id, subject, topic))"
            )
        )
        connection.execute(
            text(
                "CREATE TABLE IF NOT EXISTS subject_analytics ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "user_id INTEGER NOT NULL, "
                "subject VARCHAR(100) NOT NULL, "
                "quiz_attempts INTEGER DEFAULT 0, "
                "quiz_avg_score REAL DEFAULT 0, "
                "quiz_accuracy REAL DEFAULT 0, "
                "chat_sessions INTEGER DEFAULT 0, "
                "chat_messages INTEGER DEFAULT 0, "
                "topics_completed INTEGER DEFAULT 0, "
                "learning_progress_pct REAL DEFAULT 0, "
                "status VARCHAR(20) DEFAULT 'neutral', "
                "trend VARCHAR(20) DEFAULT 'stable', "
                "needs_improvement BOOLEAN DEFAULT 0, "
                "last_activity_at DATETIME, "
                "FOREIGN KEY(user_id) REFERENCES users(id), "
                "UNIQUE(user_id, subject))"
            )
        )
        connection.execute(
            text(
                "CREATE TABLE IF NOT EXISTS user_learning_progress ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "user_id INTEGER NOT NULL UNIQUE, "
                "subjects_studied TEXT DEFAULT '[]', "
                "topics_completed INTEGER DEFAULT 0, "
                "total_quizzes INTEGER DEFAULT 0, "
                "total_chat_messages INTEGER DEFAULT 0, "
                "total_conversations INTEGER DEFAULT 0, "
                "accuracy_rate REAL DEFAULT 0, "
                "average_score REAL DEFAULT 0, "
                "learning_progress_pct REAL DEFAULT 0, "
                "weak_subjects TEXT DEFAULT '[]', "
                "strong_subjects TEXT DEFAULT '[]', "
                "recommended_topics TEXT DEFAULT '[]', "
                "frequent_chat_topics TEXT DEFAULT '[]', "
                "last_synced_at DATETIME, "
                "FOREIGN KEY(user_id) REFERENCES users(id))"
            )
        )

    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_conversations_user_updated "
                "ON conversations(user_id, updated_at)"
            )
        )
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS idx_messages_conversation_created "
                "ON messages(conversation_id, created_at)"
            )
        )


def init_db():
    import app.models  # noqa: F401 — register all models before create_all

    Base.metadata.create_all(bind=engine)
    _apply_sqlite_migrations()
