# AI Tutor Deployment Notes

## Recommended local run

On Windows, double-click `start.bat`, or run:

```powershell
.\start.bat
```

Then open `http://localhost:8000`.

This starts one FastAPI server that serves both the frontend and `/api/*` backend routes.

## Manual local development

Backend:

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
$env:SERVE_FRONTEND="true"
python run.py
```

Open `http://localhost:8000`.

## Single-service deploy

The FastAPI app can serve both the API and the static frontend when `SERVE_FRONTEND=true`.

```powershell
cd backend
$env:SERVE_FRONTEND="true"
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`. API docs remain available at `http://localhost:8000/docs`.

## Docker

```powershell
docker compose up --build
```

Open `http://localhost:8000`.

## Required production settings

Set these in the deployment environment:

```env
SECRET_KEY=replace-with-a-long-random-secret
DATABASE_URL=sqlite:///./ai_tutor.db
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
AI_PROVIDER=auto
GOOGLE_API_KEY=
ANTHROPIC_API_KEY=
OPENAI_TIMEOUT_SECONDS=20
CORS_ORIGINS=https://your-frontend-domain.example
SERVE_FRONTEND=true
```

For higher traffic, replace SQLite with a managed database and update `DATABASE_URL`.
