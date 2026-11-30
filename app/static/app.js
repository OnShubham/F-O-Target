const tableBody = document.getElementById("range-rows");
const searchInput = document.getElementById("search");
const refreshButton = document.getElementById("refresh");
const message = document.getElementById("message");
const numberFormat = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });

let rows = [];

function formatPrice(value) {
  return value === null ? "—" : numberFormat.format(value);
}

function renderRows() {
  const query = searchInput.value.trim().toLocaleLowerCase();
  const visibleRows = rows.filter((row) => row.script.toLocaleLowerCase().includes(query));
  const fragment = document.createDocumentFragment();

  for (const row of visibleRows) {
    const tr = document.createElement("tr");
    const values = [row.script, row.lower_1, row.upper_1, row.today_close];
    values.forEach((value, index) => {
      const td = document.createElement("td");
      td.textContent = index === 0 ? value : formatPrice(value);
      if (index === 0) td.className = "script";
      if (index > 0) td.className = `number${value === null ? " missing" : ""}`;
      tr.appendChild(td);
    });

    const statusCell = document.createElement("td");
    const status = document.createElement("span");
    status.className = `status ${row.valid ? "ready" : "unavailable"}`;
    status.textContent = row.valid ? "Ready" : "Unavailable";
    statusCell.appendChild(status);
    tr.appendChild(statusCell);
    fragment.appendChild(tr);
  }

  tableBody.replaceChildren(fragment);
  document.getElementById("result-count").textContent =
    `Showing ${visibleRows.length} of ${rows.length} scripts`;
}

async function loadRanges() {
  refreshButton.disabled = true;
  message.textContent = "";
  try {
    const response = await fetch("/api/v1/ranges", { cache: "no-store" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load workbook data.");

    rows = data.rows;
    document.getElementById("total").textContent = data.total;
    document.getElementById("valid").textContent = data.valid;
    document.getElementById("unavailable").textContent = data.unavailable;
    document.getElementById("source-info").textContent =
      `${data.sheet} · Workbook saved ${new Date(data.last_saved).toLocaleString()}`;
    renderRows();
  } catch (error) {
    message.textContent = error.message;
  } finally {
    refreshButton.disabled = false;
  }
}

searchInput.addEventListener("input", renderRows);
refreshButton.addEventListener("click", loadRanges);
loadRanges();
