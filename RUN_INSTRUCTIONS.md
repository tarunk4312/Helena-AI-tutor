# Run Instructions

## Recommended

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python run.py
```

Open `http://localhost:8000`.

## AI Provider Setup

Choose one provider in `backend/.env`:

```env
AI_PROVIDER=auto
```

Then set one of:

```env
OPENAI_API_KEY=...
GOOGLE_API_KEY=...
ANTHROPIC_API_KEY=...
```

For local models:

```env
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1
```

Without a provider key, the app runs in `demo` mode so the UI and persistence still work.

## Useful URLs

- App: `http://localhost:8000`
- API docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

## Manual Frontend Server

If you do not serve the frontend from FastAPI:

```powershell
cd frontend
python -m http.server 3000
```

Open `http://localhost:3000`.
