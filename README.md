# FastAPI project

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive API docs.
The health endpoint is `GET /api/v1/health`.

## Layout

- `app/main.py` creates the application.
- `app/api/v1/` contains versioned routes.
- `app/core/` is for configuration and shared infrastructure.
- `app/models/` is for persistence models.
- `app/schemas/` is for request and response schemas.
- `app/services/` is for business logic.
