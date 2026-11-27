"""Sales prediction (Random Forest) and statistical charts."""
import base64
import io
import threading

import matplotlib
matplotlib.use("Agg")  # no GUI needed on a server
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from database import query

CITY_STATE = {
    "Mumbai": "Maharashtra", "Pune": "Maharashtra", "Delhi": "Delhi",
    "Bengaluru": "Karnataka", "Chennai": "Tamil Nadu", "Kolkata": "West Bengal",
    "Hyderabad": "Telangana", "Ahmedabad": "Gujarat", "Jaipur": "Rajasthan",
    "Lucknow": "Uttar Pradesh",
}
CAT_COLS = ["City", "Category", "Product"]
NUM_COLS = ["Quantity_Sold", "Unit_Price_INR", "Discount_Percent"]
FEATURES = CAT_COLS + NUM_COLS

_lock = threading.Lock()        # guards training
_train_lock = threading.Lock()  # guards first-time loading
_model = None  # cached after first training


def load_sales_df():
    rows = query("SELECT order_id, order_date, city, state, category, product, quantity_sold, "
                 "unit_price_inr, discount_percent, revenue_inr, profit_inr, stock_level FROM sales")
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df.columns = ["Order_ID", "Order_Date", "City", "State", "Category", "Product",
                  "Quantity_Sold", "Unit_Price_INR", "Discount_Percent", "Revenue_INR",
                  "Profit_INR", "Stock_Level"]
    for c in ["Quantity_Sold", "Unit_Price_INR", "Discount_Percent", "Revenue_INR",
              "Profit_INR", "Stock_Level"]:
        df[c] = df[c].astype(float)
    df["Order_Date"] = pd.to_datetime(df["Order_Date"])
    return df


def _build_pipeline():
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), CAT_COLS),
        ("num", "passthrough", NUM_COLS),
    ])
    rf = RandomForestRegressor(n_estimators=200, max_depth=18, min_samples_leaf=3,
                               random_state=42, n_jobs=-1)
    return Pipeline([("prep", pre), ("rf", rf)])


def train_model(df=None):
    """Train revenue and profit models. Returns a dict with R² scores."""
    global _model
    with _lock:
        if df is None:
            df = load_sales_df()
        if df.empty:
            raise RuntimeError("No sales data in MySQL. Run generate_data.py first.")
        X = df[FEATURES]
        results = {}
        models = {}
        for target, col in [("revenue", "Revenue_INR"), ("profit", "Profit_INR")]:
            X_tr, X_te, y_tr, y_te = train_test_split(X, df[col], test_size=0.2, random_state=42)
            m = _build_pipeline()
            m.fit(X_tr, y_tr)
            results[target] = round(float(r2_score(y_te, m.predict(X_te))), 4)
            # refit on the full data for serving predictions
            m.fit(X, df[col])
            models[target] = m
        _model = {"models": models, "r2": results, "rows": len(df)}
        return results


def get_model():
    """Return the trained bundle, training once on first use (thread-safe)."""
    global _model
    if _model is None:
        with _train_lock:
            if _model is None:
                train_model()
    return _model


def predict_rows(input_df):
    """Predict revenue and profit for a DataFrame that has FEATURES columns."""
    bundle = get_model()
    X = input_df[FEATURES].copy()
    X[NUM_COLS] = X[NUM_COLS].astype(float)
    rev = bundle["models"]["revenue"].predict(X)
    prof = bundle["models"]["profit"].predict(X)
    out = input_df.copy()
    out["predicted_revenue"] = np.round(rev, 2)
    out["predicted_profit"] = np.round(prof, 2)
    return out


def predict_one(city, state, category, product, quantity, unit_price, discount):
    row = pd.DataFrame([{
        "City": city, "Category": category, "Product": product,
        "Quantity_Sold": quantity, "Unit_Price_INR": unit_price,
        "Discount_Percent": discount,
    }])
    res = predict_rows(row).iloc[0]
    return float(res["predicted_revenue"]), float(res["predicted_profit"])


def model_info():
    bundle = get_model()
    return bundle["r2"], bundle["rows"]


# ---------- Matplotlib / Seaborn statistical charts (Base64 PNG) ----------

def _to_b64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _style():
    sns.set_theme(style="darkgrid")
    plt.rcParams.update({"figure.facecolor": "#0f172a", "axes.facecolor": "#111c33",
                         "axes.labelcolor": "#cbd5e1", "xtick.color": "#94a3b8",
                         "ytick.color": "#94a3b8", "text.color": "#e2e8f0",
                         "axes.titlecolor": "#f8fafc"})


def statistical_charts(df):
    """Return {name: base64_png} for the Seaborn/Matplotlib charts on the dashboard."""
    _style()
    charts = {}
    if df.empty:
        return charts

    # Correlation heatmap across discount, profit margin and order values
    work = df.copy()
    work["Profit_Margin_%"] = work["Profit_INR"] / work["Revenue_INR"] * 100
    corr_cols = ["Discount_Percent", "Quantity_Sold", "Unit_Price_INR",
                 "Revenue_INR", "Profit_INR", "Profit_Margin_%"]
    fig, ax = plt.subplots(figsize=(7, 5.5))
    sns.heatmap(work[corr_cols].corr(), annot=True, fmt=".2f", cmap="coolwarm",
                center=0, ax=ax, cbar=True)
    ax.set_title("Correlation Heatmap")
    charts["heatmap"] = _to_b64(fig)

    # Discount vs profit margin scatter (sampled for speed)
    sample = work.sample(min(2000, len(work)), random_state=1)
    fig, ax = plt.subplots(figsize=(7, 5.5))
    sns.scatterplot(data=sample, x="Discount_Percent", y="Profit_Margin_%",
                    hue="Category", alpha=0.55, s=22, ax=ax)
    sns.regplot(data=sample, x="Discount_Percent", y="Profit_Margin_%",
                scatter=False, color="#f97316", ax=ax)
    ax.set_title("Discount vs Profit Margin")
    charts["scatter"] = _to_b64(fig)

    # Revenue distribution by category
    fig, ax = plt.subplots(figsize=(7, 5.5))
    sns.boxplot(data=df, x="Category", y="Revenue_INR", hue="Category",
                palette="crest", legend=False, ax=ax, showfliers=False)
    ax.set_title("Revenue Distribution by Category (INR)")
    charts["boxplot"] = _to_b64(fig)

    return charts
