# FastAPI project

## Setup

Install Python 3.11 or newer and make it available on your PATH. Then run:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive API docs.
Open `http://127.0.0.1:8000/` for the range data dashboard.
The health endpoint is `GET /api/v1/health`.
The workbook data endpoint is `GET /api/v1/ranges`.

Place `Sunil FnO decoding bhavcopy Monthly.xlsx` in `app/doc/`. The dashboard
reads the `Range filter (monthly trade typ` sheet and shows its last saved
values. Use **Refresh data** after saving changes to the workbook.
While the dashboard is open, it also checks the saved file every minute.

The dashboard marks a **trigger hit** when Today CLOSE is within the selected
percentage of either Lower 1 or Upper 1. The default is 0.5%. Use **Hits only**
to see matching scripts. This checks the saved workbook snapshot; it does not
record past hits or send popup notifications yet.

## Layout

- `app/main.py` creates the application.
- `app/api/v1/` contains versioned routes.
- `app/core/` is for configuration and shared infrastructure.
- `app/models/` is for persistence models.
- `app/schemas/` is for request and response schemas.
- `app/services/` is for business logic.
- `app/static/` contains the dashboard.
