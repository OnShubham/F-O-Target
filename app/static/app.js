const tableBody = document.getElementById("range-rows");
const searchInput = document.getElementById("search");
const refreshButton = document.getElementById("refresh");
const toleranceInput = document.getElementById("tolerance");
const hitsOnlyInput = document.getElementById("hits-only");
const message = document.getElementById("message");
const alertRows = document.getElementById("alert-rows");
const emailMessage = document.getElementById("email-message");
const testEmailButton = document.getElementById("test-email");
const retryFailedButton = document.getElementById("retry-failed");
const numberFormat = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const percentFormat = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 3 });

let rows = [];
let emailTolerance = 0.5;

function formatPrice(value) {
  return value === null ? "—" : numberFormat.format(value);
}

function renderRows() {
  const query = searchInput.value.trim().toLocaleLowerCase();
  const visibleRows = rows.filter(
    (row) => row.script.toLocaleLowerCase().includes(query) &&
      (!hitsOnlyInput.checked || row.trigger_hit)
  );
  const fragment = document.createDocumentFragment();

  for (const row of visibleRows) {
    const tr = document.createElement("tr");
    if (row.trigger_hit) tr.className = "hit-row";
    const values = [row.script, row.lower_1, row.upper_1, row.today_close];
    values.forEach((value, index) => {
      const td = document.createElement("td");
      td.textContent = index === 0 ? value : formatPrice(value);
      if (index === 0) td.className = "script";
      if (index > 0) td.className = `number${value === null ? " missing" : ""}`;
      tr.appendChild(td);
    });

    const gapCell = document.createElement("td");
    gapCell.className = "number";
    gapCell.textContent = row.distance_percent === null
      ? "—"
      : `${percentFormat.format(row.distance_percent)}%`;
    tr.appendChild(gapCell);

    const statusCell = document.createElement("td");
    const status = document.createElement("span");
    status.className = `status ${row.trigger_hit ? "hit" : row.valid ? "no-hit" : "unavailable"}`;
    status.textContent = row.trigger_hit
      ? `Near ${row.hit_boundary}`
      : row.valid ? "No hit" : "Unavailable";
    statusCell.appendChild(status);
    tr.appendChild(statusCell);
    fragment.appendChild(tr);
  }

  if (visibleRows.length === 0) {
    const empty = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 6;
    cell.className = "empty-state";
    cell.textContent = "No scripts match this view.";
    empty.appendChild(cell);
    fragment.appendChild(empty);
  }

  tableBody.replaceChildren(fragment);
  document.getElementById("result-count").textContent =
    `Showing ${visibleRows.length} of ${rows.length} scripts`;
}

async function loadRanges() {
  const tolerance = Number(toleranceInput.value);
  if (toleranceInput.value.trim() === "" || !Number.isFinite(tolerance) || tolerance < 0 || tolerance > 10) {
    message.textContent = "Enter a tolerance from 0% to 10%.";
    return;
  }

  refreshButton.disabled = true;
  message.textContent = "";
  try {
    const query = new URLSearchParams({ tolerance_percent: String(tolerance) });
    const response = await fetch(`/api/v1/ranges?${query}`, { cache: "no-store" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load source data.");

    rows = data.rows;
    document.getElementById("total").textContent = data.total;
    document.getElementById("hits").textContent = data.hits;
    document.getElementById("valid").textContent = data.valid;
    document.getElementById("unavailable").textContent = data.unavailable;
    document.getElementById("source-info").textContent =
      `${data.sheet} · ${data.source_type === "google_sheets" ? "Google Sheet read" : "Workbook saved"} ${new Date(data.last_saved).toLocaleString()} · Checked ${new Date(data.checked_at).toLocaleTimeString()}`;
    document.getElementById("rule-info").textContent =
      `Preview: within ${data.tolerance_percent}% of either level. Email monitor: ${emailTolerance}%.`;
    renderRows();
    document.querySelector(".footnote").textContent = data.source_type === "google_sheets"
      ? "Prices shown here were read directly from the Google Sheet."
      : "Prices shown here are values stored in the last saved Excel workbook.";
  } catch (error) {
    message.textContent = error.message;
  } finally {
    refreshButton.disabled = false;
  }
}

function renderAlerts(alerts) {
  const fragment = document.createDocumentFragment();
  for (const alert of alerts) {
    const tr = document.createElement("tr");
    const values = [
      new Date(alert.detected_at).toLocaleString(),
      alert.script,
      alert.boundary,
      formatPrice(alert.today_close),
      `${percentFormat.format(alert.distance_percent)}%`,
    ];
    values.forEach((value, index) => {
      const td = document.createElement("td");
      td.textContent = value;
      if (index === 3 || index === 4) td.className = "number";
      tr.appendChild(td);
    });
    const deliveryCell = document.createElement("td");
    const status = document.createElement("span");
    status.className = `status ${alert.status}`;
    status.textContent = alert.status === "failed" && alert.last_error
      ? `Failed: ${alert.last_error}`
      : alert.status.charAt(0).toUpperCase() + alert.status.slice(1);
    if (alert.last_error) status.title = alert.last_error;
    deliveryCell.appendChild(status);
    tr.appendChild(deliveryCell);
    fragment.appendChild(tr);
  }
  if (alerts.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 6;
    td.className = "empty-state";
    td.textContent = "No new alert events yet.";
    tr.appendChild(td);
    fragment.appendChild(tr);
  }
  alertRows.replaceChildren(fragment);
}

async function loadAlertInfo(setInitialTolerance = false) {
  try {
    const [statusResponse, historyResponse] = await Promise.all([
      fetch("/api/v1/alerts/status", { cache: "no-store" }),
      fetch("/api/v1/alerts", { cache: "no-store" }),
    ]);
    if (!statusResponse.ok || !historyResponse.ok) throw new Error("Could not load email alert status.");
    const status = await statusResponse.json();
    const history = await historyResponse.json();

    emailTolerance = status.email_tolerance_percent;
    if (setInitialTolerance) toleranceInput.value = String(emailTolerance);
    const lastCheck = status.last_processed_at
      ? ` · Last processed ${new Date(status.last_processed_at).toLocaleString()}`
      : " · No source check yet";
    document.getElementById("monitor-info").textContent =
      `${status.monitor_online ? "Monitor running" : "Monitor stopped"} · Source ${status.data_source === "google_sheets" ? "Google Sheet" : "Excel"}${lastCheck}`;
    const failed = status.alert_counts.failed || 0;
    document.getElementById("email-info").textContent = status.last_error
      ? `Source error: ${status.last_error}`
      : status.data_source === "google_sheets" && !status.google_access_ready
        ? "Add the Google service account JSON key, then restart the monitor."
      : status.smtp_configured
        ? `SMTP details entered · Email tolerance ${emailTolerance}%${failed ? ` · ${failed} failed emails` : ""}`
        : "Fill SMTP settings in .env, then restart the monitor.";
    retryFailedButton.disabled = !status.smtp_configured || !status.alert_counts.failed;
    renderAlerts(history.alerts);
  } catch (error) {
    emailMessage.textContent = error.message;
  }
}

async function postAlertAction(path, button) {
  button.disabled = true;
  emailMessage.textContent = "Working…";
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "X-FNO-Action": "dashboard" },
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Request failed.");
    emailMessage.textContent = path.endsWith("test-email")
      ? "SMTP accepted the test email. Check your inbox."
      : `${result.queued} failed alerts queued for another attempt.`;
  } catch (error) {
    emailMessage.textContent = error.message;
  } finally {
    button.disabled = false;
    await loadAlertInfo();
  }
}

searchInput.addEventListener("input", renderRows);
hitsOnlyInput.addEventListener("change", renderRows);
toleranceInput.addEventListener("change", loadRanges);
refreshButton.addEventListener("click", () => { loadRanges(); loadAlertInfo(); });
testEmailButton.addEventListener("click", () => postAlertAction("/api/v1/alerts/test-email", testEmailButton));
retryFailedButton.addEventListener("click", () => postAlertAction("/api/v1/alerts/retry-failed", retryFailedButton));
async function initializeDashboard() {
  await loadAlertInfo(true);
  await loadRanges();
}
initializeDashboard();
setInterval(() => {
  if (!document.hidden && !refreshButton.disabled) {
    loadRanges();
    loadAlertInfo();
  }
}, 60_000);
