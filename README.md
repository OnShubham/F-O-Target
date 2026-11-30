# F&O Target

## Setup

Install Python 3.11 or newer and make it available on your PATH. Create a fresh
virtual environment and install the dependencies. If the existing `.venv`
points to a removed Python installation, recreate it first:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Fill in [`.env`](.env) with your SMTP host, port, security mode, username,
password, sender, and recipient. Use the mail provider's SMTP credential or
app password where required. The default `SMTP_SECURITY=ssl` uses the provider's
SSL port; for STARTTLS, set `SMTP_SECURITY=starttls` and the corresponding port.
The `.env` file is ignored by Git. Restart both processes after changing it.

Start the dashboard in one terminal:

```powershell
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

Start the email monitor in a second terminal:

```powershell
.venv\Scripts\Activate.ps1
python -m app.worker
```

Open `http://127.0.0.1:8000/`. The dashboard shows current saved prices,
trigger hits, monitor status, and email history. Press **Send test email** and
confirm that it arrives in `SMTP_TO`. The SMTP server accepting a message does
not itself prove inbox delivery.

Place `Sunil FnO decoding bhavcopy Monthly.xlsx` in `app/doc/`. The dashboard
reads the `Range filter (monthly trade typ` sheet and shows its last saved
values. Use **Refresh data** after saving changes to the workbook.
While the dashboard is open, it also checks the saved file every minute.

The dashboard marks a **trigger hit** when Today CLOSE is within its selected
percentage of either Lower 1 or Upper 1. **Hits only** filters the current
snapshot. The email monitor uses `ALERT_TOLERANCE_PERCENT` from `.env`, which is
0.5% by default; changing the dashboard preview does not change email alerts.

On its first run, the monitor records the current workbook as a baseline and
sends no emails for existing hits. After a later workbook save, it emails when
a script enters a hit or the hit boundary/level changes. It does not resend
while that hit remains active. It checks for workbook saves every
`MONITOR_POLL_SECONDS` and retries temporary SMTP failures. Alerts and delivery
states are stored in `data/alerts.sqlite3`. Use **Retry failed** after correcting
an SMTP configuration problem.

`Today CLOSE` contains cached spreadsheet formula results. The monitor can only
react to values saved in the workbook; it does not fetch live market prices.
Keep the monitor process running on a computer or server that can read the
workbook. The current app is intended to run on localhost; add authentication
before exposing it on a network.

## Check the email flow

1. Start both processes and confirm the dashboard says **Monitor running**.
2. Send a test email and verify it in the recipient inbox.
3. For an alert test, point `WORKBOOK_PATH` to a copy of the workbook. Let the
   monitor read it once as the baseline.
4. Move one previously non-hit `Today CLOSE` value into the tolerance band,
   save the copy, and wait for the monitor interval. Check one history row and
   one email.
5. Save the same values again. No second email should be created. Move the
   value away, save, then move it back and save to test a second transition.

The API endpoints are `GET /api/v1/ranges`, `GET /api/v1/alerts`,
`GET /api/v1/alerts/status`, `POST /api/v1/alerts/test-email`, and
`POST /api/v1/alerts/retry-failed`. The two POST actions are restricted to
localhost and require the `X-FNO-Action: dashboard` header, which the page sends.
API documentation is at `/docs`.

## Layout

- `app/main.py` creates the application.
- `app/api/v1/` contains versioned routes.
- `app/core/` is for configuration and shared infrastructure.
- `app/models/` is for persistence models.
- `app/schemas/` is for request and response schemas.
- `app/services/` is for business logic.
- `app/static/` contains the dashboard.
- `app/worker.py` runs the workbook monitor and email queue.
