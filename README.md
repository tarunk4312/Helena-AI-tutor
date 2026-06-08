# AI Tutor

AI Tutor is a FastAPI and vanilla JavaScript learning app with authentication, a streaming AI tutor, quiz generation, progress analytics, and learning roadmaps.

## Chatbot Rebuild

The chatbot has been rebuilt around a single clean API surface:

- `POST /api/chat/stream` for Server-Sent Events streaming
- `POST /api/chat/send` for non-streaming fallback
- `GET /api/chat/conversations` for history
- `GET /api/chat/conversations/{id}/messages` for persisted messages
- `GET /api/chat/providers` for provider status

The AI layer supports provider switching through `AI_PROVIDER`:

- `openai`
- `gemini`
- `anthropic`
- `ollama`
- `demo`
- `auto`, which selects the first configured cloud provider

## Quick Start

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python run.py
```

Open `http://localhost:8000`.

## Configuration

Edit `backend/.env`:

```env
SECRET_KEY=replace-with-a-long-random-secret
DATABASE_URL=sqlite:///./ai_tutor.db
SERVE_FRONTEND=true

AI_PROVIDER=auto
AI_MODEL=
AI_TEMPERATURE=0.68
AI_MAX_OUTPUT_TOKENS=2400

OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
OPENAI_BASE_URL=https://api.openai.com/v1

GOOGLE_API_KEY=
GEMINI_MODEL=gemini-1.5-flash

ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-3-5-haiku-latest

OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1
```

For Ollama, set `AI_PROVIDER=ollama` and make sure Ollama is running locally.

## Project Structure

```text
backend/
  app/
    routes/
      chat.py              # Clean chatbot API
      auth.py
      quiz.py
      progress.py
    services/
      ai_provider.py       # OpenAI, Gemini, Anthropic, Ollama, demo providers
      chat_service.py      # Conversation orchestration and memory selection
      chat_cache.py        # In-memory response cache
      chat_prompts.py      # Tutor prompt policy
      ai_service.py        # Quiz, roadmap, and analytics AI helpers
    models/
      conversation.py      # Conversation and message persistence
frontend/
  index.html
  js/chat.js               # Streaming UI controller
  css/styles.css           # ChatGPT-like responsive UI and themes
```

## Deployment

Run as one service with `SERVE_FRONTEND=true`:

```powershell
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Set a strong `SECRET_KEY`, configure one AI provider key, and use a managed database for production traffic.
