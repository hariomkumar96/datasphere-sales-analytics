// Sales report page: fetches cleaned data and draws bar, pie, line and scatter charts.
const INRr = n => "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });
const reportCharts = {};
const PALETTE = ["#3b82f6", "#8b5cf6", "#22c55e", "#f97316", "#ef4444", "#06b6d4", "#eab308"];
let lastReport = null;

if (window.Chart) {
  Chart.defaults.color = "#94a3b8";
  Chart.defaults.borderColor = "rgba(255,255,255,.08)";
}

function reportQuery() {
  const p = new URLSearchParams();
  const map = { city: "r-city", category: "r-category", start: "r-start", end: "r-end" };
  for (const [k, id] of Object.entries(map)) {
    const v = document.getElementById(id).value;
    if (v) p.set(k, v);
  }
  return p.toString();
}

function drawChart(id, config) {
  if (!window.Chart) return;
  if (reportCharts[id]) reportCharts[id].destroy();
  reportCharts[id] = new Chart(document.getElementById(id), config);
}

function renderCleaning(c) {
  const labels = {
    input_rows: "Rows received", output_rows: "Rows after cleaning",
    dropped_missing_key: "Dropped (missing date/qty/price)",
    dropped_duplicates: "Duplicates removed",
    dropped_invalid: "Invalid values removed (qty, price, discount)",
    revenue_outliers_flagged: "Revenue outliers flagged (kept)",
  };
  const missing = c.missing_before && Object.keys(c.missing_before).length
    ? Object.entries(c.missing_before).map(([k, v]) => `${k}: ${v}`).join(", ")
    : "none found";
  const rows = [["Missing values before cleaning", missing]];
  for (const [k, label] of Object.entries(labels)) {
    if (c[k] !== undefined) rows.push([label, c[k]]);
  }
  rows.push(["Missing-value rules", "Text → 'Unknown' (City/State looked up), numbers → median, " +
    "Revenue recomputed from qty × price × (1−discount), Profit filled with median margin"]);
  document.getElementById("clean-body").innerHTML = rows.map(([a, b]) =>
    `<tr><td class="muted">${a}</td><td>${b}</td></tr>`).join("");
}

function render(r) {
  lastReport = r;
  const s = r.summary;
  document.getElementById("rk-rows").textContent = Number(s.rows || 0).toLocaleString("en-IN");
  document.getElementById("rk-rev").textContent = INRr(s.revenue);
  document.getElementById("rk-prof").textContent = INRr(s.profit);
  document.getElementById("rk-margin").textContent = (s.avg_margin ?? 0) + "%";
  if (s.cleaning) renderCleaning(s.cleaning);

  if (!s.rows) {
    ["barChart", "pieChart", "lineChart", "scatterChart"].forEach(id => {
      if (reportCharts[id]) { reportCharts[id].destroy(); delete reportCharts[id]; }
    });
    return;
  }

  // Bar: revenue vs profit by category
  drawChart("barChart", {
    type: "bar",
    data: { labels: r.bar.labels, datasets: [
      { label: "Revenue", data: r.bar.revenue, backgroundColor: "#3b82f6", borderRadius: 8 },
      { label: "Profit", data: r.bar.profit, backgroundColor: "#22c55e", borderRadius: 8 },
    ] },
    options: { responsive: true, scales: { y: { ticks: { callback: v => "₹" + (v / 1e6).toFixed(0) + "M" } } } },
  });

  // Pie: revenue share
  drawChart("pieChart", {
    type: "pie",
    data: { labels: r.pie.labels, datasets: [{ data: r.pie.values,
      backgroundColor: PALETTE, borderColor: "#0f172a", borderWidth: 2 }] },
    options: { responsive: true, plugins: { legend: { position: "right" },
      tooltip: { callbacks: { label: ctx => `${ctx.label}: ${INRr(ctx.parsed)} (${r.pie.percent[ctx.dataIndex]}%)` } } } },
  });

  // Line: monthly trend
  drawChart("lineChart", {
    type: "line",
    data: { labels: r.line.labels, datasets: [
      { label: "Revenue", data: r.line.revenue, borderColor: "#3b82f6", backgroundColor: "#3b82f622", fill: true, tension: .3 },
      { label: "Profit", data: r.line.profit, borderColor: "#22c55e", backgroundColor: "#22c55e22", fill: true, tension: .3 },
    ] },
    options: { responsive: true, interaction: { mode: "index", intersect: false },
      scales: { y: { ticks: { callback: v => "₹" + (v / 1e6).toFixed(0) + "M" } } } },
  });

  // Scatter: discount vs margin, one dataset per category
  const cats = [...new Set(r.scatter.points.map(p => p.category))];
  drawChart("scatterChart", {
    type: "scatter",
    data: { datasets: cats.map((cat, i) => ({
      label: cat,
      data: r.scatter.points.filter(p => p.category === cat).map(p => ({ x: p.x, y: p.y })),
      backgroundColor: PALETTE[i % PALETTE.length] + "bb",
      pointRadius: 4,
    })) },
    options: { responsive: true, scales: {
      x: { title: { display: true, text: "Discount %" } },
      y: { title: { display: true, text: "Profit margin %" } } } },
  });
}

async function loadReport() {
  const res = await fetch("/api/report?" + reportQuery());
  if (res.status === 401) return (location.href = "/login");
  const data = await res.json();
  if (!res.ok) { alert(data.error || "Could not load report"); return; }
  render(data);
}

async function loadFilters() {
  const res = await fetch("/api/filters");
  if (res.status === 401) return (location.href = "/login");
  const d = await res.json();
  const city = document.getElementById("r-city");
  const cat = document.getElementById("r-category");
  d.cities.forEach(c => city.insertAdjacentHTML("beforeend", `<option>${c}</option>`));
  d.categories.forEach(c => cat.insertAdjacentHTML("beforeend", `<option>${c}</option>`));
  document.getElementById("r-start").min = d.min_date;
  document.getElementById("r-end").max = d.max_date;
}

function downloadCsv() {
  if (!lastReport) return;
  // Export the chart source data as one CSV (category, then monthly)
  const lines = ["section,label,revenue_inr,profit_inr"];
  lastReport.bar.labels.forEach((l, i) =>
    lines.push(`category,${l},${lastReport.bar.revenue[i]},${lastReport.bar.profit[i]}`));
  lastReport.line.labels.forEach((l, i) =>
    lines.push(`month,${l},${lastReport.line.revenue[i]},${lastReport.line.profit[i]}`));
  const blob = new Blob([lines.join("\n")], { type: "text/csv" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "sales_report.csv";
  a.click();
}

document.addEventListener("DOMContentLoaded", async () => {
  ["r-city", "r-category", "r-start", "r-end"].forEach(id =>
    document.getElementById(id).addEventListener("change", loadReport));
  document.getElementById("r-reset").addEventListener("click", () => {
    ["r-city", "r-category", "r-start", "r-end"].forEach(id => (document.getElementById(id).value = ""));
    loadReport();
  });
  document.getElementById("report-download").addEventListener("click", downloadCsv);
  await loadFilters();
  await loadReport();
});
