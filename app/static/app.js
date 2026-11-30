const tableBody = document.getElementById("range-rows");
const searchInput = document.getElementById("search");
const refreshButton = document.getElementById("refresh");
const toleranceInput = document.getElementById("tolerance");
const hitsOnlyInput = document.getElementById("hits-only");
const message = document.getElementById("message");
const numberFormat = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const percentFormat = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 3 });

let rows = [];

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
    if (!response.ok) throw new Error(data.detail || "Could not load workbook data.");

    rows = data.rows;
    document.getElementById("total").textContent = data.total;
    document.getElementById("hits").textContent = data.hits;
    document.getElementById("valid").textContent = data.valid;
    document.getElementById("unavailable").textContent = data.unavailable;
    document.getElementById("source-info").textContent =
      `${data.sheet} · Saved ${new Date(data.last_saved).toLocaleString()} · Checked ${new Date(data.checked_at).toLocaleTimeString()}`;
    document.getElementById("rule-info").textContent =
      `A hit means Today CLOSE is within ${data.tolerance_percent}% of Lower 1 or Upper 1.`;
    renderRows();
  } catch (error) {
    message.textContent = error.message;
  } finally {
    refreshButton.disabled = false;
  }
}

searchInput.addEventListener("input", renderRows);
hitsOnlyInput.addEventListener("change", renderRows);
toleranceInput.addEventListener("change", loadRanges);
refreshButton.addEventListener("click", loadRanges);
loadRanges();
setInterval(() => {
  if (!document.hidden && !refreshButton.disabled) loadRanges();
}, 60_000);
