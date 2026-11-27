// Dashboard: KPI cards, Chart.js charts, filters, and server-side Seaborn charts.
const fmtINR = n => "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });
const fmtNum = n => Number(n || 0).toLocaleString("en-IN");
const charts = {};
const palette = ["#3b82f6", "#8b5cf6", "#22c55e", "#f97316", "#ef4444", "#06b6d4"];

if (window.Chart) {
  Chart.defaults.color = "#94a3b8";
  Chart.defaults.borderColor = "rgba(255,255,255,.08)";
}

function filterQuery() {
  const p = new URLSearchParams();
  const map = { city: "f-city", category: "f-category", start: "f-start", end: "f-end" };
  for (const [k, id] of Object.entries(map)) {
    const v = document.getElementById(id).value;
    if (v) p.set(k, v);
  }
  return p.toString();
}

function draw(id, config) {
  if (!window.Chart) return;  // Chart.js not loaded: skip interactive chart
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart(document.getElementById(id), config);
}

async function loadFilters() {
  const res = await fetch("/api/filters");
  if (res.status === 401) return location.href = "/login";
  const data = await res.json();
  const city = document.getElementById("f-city");
  const cat = document.getElementById("f-category");
  data.cities.forEach(c => city.insertAdjacentHTML("beforeend", `<option>${c}</option>`));
  data.categories.forEach(c => cat.insertAdjacentHTML("beforeend", `<option>${c}</option>`));
  document.getElementById("f-start").min = data.min_date;
  document.getElementById("f-end").max = data.max_date;
}

async function loadDashboard() {
  const qs = filterQuery();
  const res = await fetch("/api/dashboard?" + qs);
  if (res.status === 401) return location.href = "/login";
  const d = await res.json();

  document.getElementById("kpi-revenue").textContent = fmtINR(d.kpi.revenue);
  document.getElementById("kpi-profit").textContent = fmtINR(d.kpi.profit);
  document.getElementById("kpi-orders").textContent = fmtNum(d.kpi.orders);
  document.getElementById("kpi-discount").textContent = d.kpi.avg_discount + "%";

  draw("trendChart", {
    type: "line",
    data: {
      labels: d.monthly.map(r => r.month),
      datasets: [
        { label: "Revenue", data: d.monthly.map(r => r.revenue), borderColor: "#3b82f6",
          backgroundColor: "#3b82f633", fill: true, tension: .35 },
        { label: "Profit", data: d.monthly.map(r => r.profit), borderColor: "#22c55e",
          backgroundColor: "#22c55e22", fill: true, tension: .35 },
      ],
    },
    options: { responsive: true, interaction: { mode: "index", intersect: false },
      scales: { y: { ticks: { callback: v => "₹" + (v / 1e6).toFixed(1) + "M" } } } },
  });

  draw("categoryChart", {
    type: "bar",
    data: {
      labels: d.by_category.map(r => r.category),
      datasets: [
        { label: "Revenue", data: d.by_category.map(r => r.revenue), backgroundColor: "#3b82f6", borderRadius: 8 },
        { label: "Profit", data: d.by_category.map(r => r.profit), backgroundColor: "#8b5cf6", borderRadius: 8 },
      ],
    },
    options: { responsive: true, scales: { y: { ticks: { callback: v => "₹" + (v / 1e6).toFixed(0) + "M" } } } },
  });

  draw("cityChart", {
    type: "bar",
    data: {
      labels: d.top_cities.map(r => r.city),
      datasets: [{ label: "Revenue", data: d.top_cities.map(r => r.revenue),
        backgroundColor: d.top_cities.map((_, i) => palette[i % palette.length]), borderRadius: 8 }],
    },
    options: { indexAxis: "y", responsive: true, plugins: { legend: { display: false } } },
  });

  draw("scatterChart", {
    type: "scatter",
    data: { datasets: [{ label: "Orders", data: d.scatter, backgroundColor: "#f97316aa", pointRadius: 4 }] },
    options: { responsive: true, scales: {
      x: { title: { display: true, text: "Discount %" } },
      y: { title: { display: true, text: "Profit margin %" } } } },
  });
}

async function loadStats() {
  const btn = document.getElementById("load-stats");
  btn.disabled = true; btn.textContent = "Rendering…";
  const res = await fetch("/api/charts?" + filterQuery());
  const grid = document.getElementById("stat-grid");
  if (res.status === 401) return location.href = "/login";
  const { charts: imgs } = await res.json();
  grid.innerHTML = "";
  const titles = { heatmap: "Correlation heatmap", scatter: "Discount vs margin (Seaborn)", boxplot: "Revenue by category" };
  for (const [key, b64] of Object.entries(imgs)) {
    grid.insertAdjacentHTML("beforeend",
      `<figure><img alt="${titles[key] || key}" src="data:image/png;base64,${b64}"><figcaption class="muted small">${titles[key] || key}</figcaption></figure>`);
  }
  if (!Object.keys(imgs).length) grid.innerHTML = '<p class="muted">No data for these filters.</p>';
  btn.disabled = false; btn.textContent = "Generate charts";
}

function bindFilters() {
  ["f-city", "f-category", "f-start", "f-end"].forEach(id =>
    document.getElementById(id).addEventListener("change", loadDashboard));
  document.getElementById("f-reset").addEventListener("click", () => {
    ["f-city", "f-category", "f-start", "f-end"].forEach(id => document.getElementById(id).value = "");
    loadDashboard();
  });
  document.getElementById("load-stats").addEventListener("click", loadStats);
}

document.addEventListener("DOMContentLoaded", async () => {
  bindFilters();
  await loadFilters();
  await loadDashboard();
});
