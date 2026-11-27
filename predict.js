// Prediction page: single prediction, CSV upload, and history table.
const INR = n => "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });
const PRODUCTS = {
  Electronics: ["Smartphone", "Laptop", "Tablet", "Smart Watch", "Headphones"],
  Fashion: ["Kurta", "Jeans", "T-Shirt", "Shoes", "Jacket"],
  Home: ["Mixer", "Chair", "Table", "Lamp", "Cookware"],
  Grocery: ["Rice", "Sugar", "Tea", "Cooking Oil", "Wheat Flour"],
  Sports: ["Cricket Bat", "Football", "Badminton Racket", "Yoga Mat", "Gym Gloves"],
};

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  if (res.status === 401) { location.href = "/login"; throw new Error("auth"); }
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

function fillProducts() {
  const cat = document.getElementById("cat-select").value;
  const sel = document.getElementById("prod-select");
  sel.innerHTML = PRODUCTS[cat].map(p => `<option>${p}</option>`).join("");
}

function setBadge(text, ok = true) {
  const el = document.getElementById("model-badge");
  el.textContent = text;
  el.style.color = ok ? "#bbf7d0" : "#fecaca";
}

async function loadModelInfo() {
  try {
    const info = await api("/api/model-info");
    setBadge(`Model R² · Revenue ${info.r2.revenue} · Profit ${info.r2.profit} · trained on ${info.trained_on} rows`);
  } catch (e) {
    setBadge(e.message, false);
  }
}

function historyRow(r) {
  return `<tr><td>${r.created_at}</td><td>${r.city}</td><td>${r.category}</td><td>${r.product}</td>
    <td>${r.quantity_sold}</td><td>${INR(r.unit_price_inr)}</td><td>${r.discount_percent}%</td>
    <td>${INR(r.predicted_revenue)}</td><td>${INR(r.predicted_profit)}</td></tr>`;
}

async function loadHistory() {
  const data = await api("/api/predictions");
  const body = document.getElementById("history-body");
  body.innerHTML = data.history.length
    ? data.history.map(historyRow).join("")
    : '<tr><td colspan="9" class="muted">No predictions yet.</td></tr>';
}

// ----- single prediction -----
document.getElementById("predict-form").addEventListener("submit", async e => {
  e.preventDefault();
  const f = e.target;
  const payload = {
    city: f.city.value, category: f.category.value, product: f.product.value,
    quantity: f.quantity.value, unit_price: f.unit_price.value, discount: f.discount.value,
  };
  try {
    const r = await api("/api/predict", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    document.getElementById("out-rev").textContent = INR(r.predicted_revenue);
    document.getElementById("out-prof").textContent = INR(r.predicted_profit);
    document.getElementById("single-result").classList.remove("hidden");
    loadHistory();
  } catch (err) {
    alert(err.message);
  }
});

// ----- tabs -----
document.querySelectorAll(".tab").forEach(t => t.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach(x => x.classList.toggle("active", x === t));
  document.getElementById("tab-single").classList.toggle("hidden", t.dataset.tab !== "single");
  document.getElementById("tab-upload").classList.toggle("hidden", t.dataset.tab !== "upload");
}));

// ----- upload -----
const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("csv-file");
const uploadBtn = document.getElementById("upload-btn");
let pickedFile = null;

function setFile(f) {
  if (!f) return;
  if (!f.name.toLowerCase().endsWith(".csv")) { alert("Please choose a .csv file."); return; }
  pickedFile = f;
  document.getElementById("file-name").textContent = `Selected: ${f.name} (${(f.size / 1024).toFixed(1)} KB)`;
  uploadBtn.disabled = false;
}

document.getElementById("pick-file").addEventListener("click", e => { e.stopPropagation(); fileInput.click(); });
dropzone.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => setFile(fileInput.files[0]));
["dragenter", "dragover"].forEach(ev => dropzone.addEventListener(ev, e => {
  e.preventDefault(); dropzone.classList.add("drag");
}));
["dragleave", "drop"].forEach(ev => dropzone.addEventListener(ev, e => {
  e.preventDefault(); dropzone.classList.remove("drag");
}));
dropzone.addEventListener("drop", e => setFile(e.dataTransfer.files[0]));

uploadBtn.addEventListener("click", async () => {
  if (!pickedFile) return;
  uploadBtn.disabled = true; uploadBtn.textContent = "Predicting…";
  const fd = new FormData();
  fd.append("file", pickedFile);
  try {
    const r = await api("/api/upload-predict", { method: "POST", body: fd });
    document.getElementById("up-rows").textContent = Number(r.rows).toLocaleString("en-IN");
    document.getElementById("up-rev").textContent = INR(r.total_predicted_revenue);
    document.getElementById("up-prof").textContent = INR(r.total_predicted_profit);
    const accCard = document.getElementById("up-acc-card");
    if (r.accuracy) {
      accCard.classList.remove("hidden");
      document.getElementById("up-acc").textContent =
        `Rev ${r.accuracy.revenue_r2} · Profit ${r.accuracy.profit_r2}`;
    } else accCard.classList.add("hidden");

    const tbody = document.querySelector("#up-table tbody");
    tbody.innerHTML = r.preview.map(x => `<tr>
      <td>${x.City}</td><td>${x.Category}</td><td>${x.Product}</td><td>${x.Quantity_Sold}</td>
      <td>${INR(x.Unit_Price_INR)}</td><td>${x.Discount_Percent}%</td>
      <td>${INR(x.predicted_revenue)}</td><td>${INR(x.predicted_profit)}</td></tr>`).join("");
    document.getElementById("upload-result").classList.remove("hidden");
    loadHistory();
  } catch (err) {
    alert(err.message);
  } finally {
    uploadBtn.disabled = false; uploadBtn.textContent = "Predict uploaded file";
  }
});

document.getElementById("refresh-history").addEventListener("click", loadHistory);
document.getElementById("cat-select").addEventListener("change", fillProducts);

document.addEventListener("DOMContentLoaded", () => {
  fillProducts();
  loadModelInfo();
  loadHistory();
});
