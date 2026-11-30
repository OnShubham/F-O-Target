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

The default `DATA_SOURCE=excel` reads
`app/doc/Sunil FnO decoding bhavcopy Monthly.xlsx`. It uses the
`Range filter (monthly trade typ` tab and its last saved values. Save the
workbook and use **Refresh data** to see changes.

### Read the shared Google Sheet

The app also supports the linked Google Sheet directly. Its ID and exact tab
name are already set in `.env` and `.env.example`. The shared link currently
requires authentication, so set up a read-only service account:

1. In a Google Cloud project, enable the **Google Sheets API** and create a
   service account. Generate its JSON key.
2. Save that key as `secrets/google-service-account.json` in this project.
   The `secrets/` folder and `.env` are ignored by Git. Do not paste the key
   into source code or commit it.
3. Open the JSON key and copy its `client_email` address. Share the Google
   Sheet with that address as **Viewer**.
4. Change `DATA_SOURCE=google_sheets` in `.env`. Leave the existing
   `GOOGLE_SHEET_ID`, `GOOGLE_SHEET_TAB`, and
   `GOOGLE_SERVICE_ACCOUNT_FILE` values in place unless your file changes.
5. Restart both dashboard and monitor. The dashboard's source line should say
   **Google Sheet read**. `GET /api/v1/alerts/status` reports
   `google_access_ready: true` when the key file is present; a successful
   ranges response proves that it can read the sheet.

The dashboard reads current Sheet values on each refresh and every minute
while open. The separate monitor reads them every `MONITOR_POLL_SECONDS`,
which is 60 by default. It hashes the four relevant columns, so it detects
changes to formula results as well as manual edits. The first successful
read after switching sources establishes a baseline and does not email
existing hits. Later changes that enter the trigger band queue email alerts.
If Sheet access fails, the monitor reports the error and tries again next
cycle; it will not silently use stale Excel data.

The dashboard marks a **trigger hit** when Today CLOSE is within its selected
percentage of either Lower 1 or Upper 1. **Hits only** filters the current
snapshot. The email monitor uses `ALERT_TOLERANCE_PERCENT` from `.env`, which is
0.5% by default; changing the dashboard preview does not change email alerts.

On its first run, the monitor records the current source as a baseline and
sends no emails for existing hits. After a later source change, it emails when
a script enters a hit or the hit boundary/level changes. It does not resend
while that hit remains active. It checks the source every
`MONITOR_POLL_SECONDS` and retries temporary SMTP failures. Alerts and delivery
states are stored in `data/alerts.sqlite3`. Use **Retry failed** after correcting
an SMTP configuration problem.

With `DATA_SOURCE=excel`, `Today CLOSE` contains cached formula results and
only changes when the workbook is saved. With `DATA_SOURCE=google_sheets`, the
app reads the value returned by Google Sheets each time it polls. Neither
mode fetches live market prices independently. Keep the monitor process
running on a computer or server that can access the selected source. The app
is intended to run on localhost; add authentication before exposing it on a
network.

## Check the email flow

1. Start both processes and confirm the dashboard says **Monitor running**.
2. Send a test email and verify it in the recipient inbox.
3. For an Excel alert test, point `WORKBOOK_PATH` to a copy of the workbook.
   For a Google Sheets test, use a separate test copy of the Sheet. Let the
   monitor read the selected source once as the baseline.
4. Move one previously non-hit `Today CLOSE` value into the tolerance band,
   save the copy, and wait for the monitor interval. Check one history row and
   one email. For Google Sheets, edit the test copy and wait for the poll.
5. Keep the same values. No second email should be created. Move the value
   away, then back to test a second transition.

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
- `app/worker.py` runs the source monitor and email queue.
