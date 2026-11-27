"""Sales report: cleans the data, then builds data for bar, pie, line and scatter charts.

Data source: the MySQL `sales` table (loaded from the CSV by generate_data.py).
Each function returns plain Python lists/dicts so Flask can send them as JSON.
"""
import pandas as pd

from database import query
from preprocessing import clean_sales_data

COLUMNS = ["Order_ID", "Order_Date", "City", "State", "Category", "Product",
           "Quantity_Sold", "Unit_Price_INR", "Discount_Percent",
           "Revenue_INR", "Profit_INR", "Stock_Level"]


def load_clean_sales(filters=None):
    """Read the sales table, apply the filters, and run preprocessing."""
    clauses, params = [], []
    filters = filters or {}
    if filters.get("city"):
        clauses.append("city=%s"); params.append(filters["city"])
    if filters.get("category"):
        clauses.append("category=%s"); params.append(filters["category"])
    if filters.get("start"):
        clauses.append("order_date>=%s"); params.append(filters["start"])
    if filters.get("end"):
        clauses.append("order_date<=%s"); params.append(filters["end"])
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = query(f"""SELECT order_id, order_date, city, state, category, product,
                            quantity_sold, unit_price_inr, discount_percent,
                            revenue_inr, profit_inr, stock_level
                     FROM sales {where}""", params)
    if not rows:
        return pd.DataFrame(), {"input_rows": 0, "output_rows": 0}
    # MySQL returns lowercase names; map them to the CSV-style names used by preprocessing
    raw = pd.DataFrame(rows)
    raw.columns = COLUMNS
    return clean_sales_data(raw)


def _round(v, n=2):
    return None if pd.isna(v) else round(float(v), n)


def bar_chart(df):
    """Bar: revenue and profit by category."""
    g = df.groupby("Category", as_index=False)[["Revenue_INR", "Profit_INR"]].sum()
    g = g.sort_values("Revenue_INR", ascending=False)
    return {"labels": g["Category"].tolist(),
            "revenue": [_round(v) for v in g["Revenue_INR"]],
            "profit": [_round(v) for v in g["Profit_INR"]]}


def pie_chart(df):
    """Pie: share of revenue by category."""
    g = df.groupby("Category", as_index=False)["Revenue_INR"].sum().sort_values("Revenue_INR", ascending=False)
    total = g["Revenue_INR"].sum() or 1
    return {"labels": g["Category"].tolist(),
            "values": [_round(v) for v in g["Revenue_INR"]],
            "percent": [_round(v / total * 100, 1) for v in g["Revenue_INR"]]}


def line_chart(df):
    """Line: monthly revenue and profit trend."""
    g = df.groupby("Month", as_index=False)[["Revenue_INR", "Profit_INR"]].sum().sort_values("Month")
    return {"labels": g["Month"].tolist(),
            "revenue": [_round(v) for v in g["Revenue_INR"]],
            "profit": [_round(v) for v in g["Profit_INR"]]}


def scatter_chart(df, max_points=800):
    """Scatter: discount % vs profit margin %, sampled for speed, coloured by category."""
    clean = df[~df["is_outlier"]] if "is_outlier" in df else df
    s = clean.sample(min(max_points, len(clean)), random_state=7) if len(clean) else clean
    return {"points": [{"x": _round(r["Discount_Percent"], 1),
                        "y": _round(r["Profit_Margin_%"], 2),
                        "category": r["Category"]} for _, r in s.iterrows()]}


def summary(df, report):
    if df.empty:
        return {"rows": 0}
    return {
        "rows": int(len(df)),
        "revenue": _round(df["Revenue_INR"].sum()),
        "profit": _round(df["Profit_INR"].sum()),
        "avg_margin": _round(df["Profit_Margin_%"].mean()),
        "outliers": int(df["is_outlier"].sum()),
        "cleaning": report,
    }


def build_report(filters=None):
    df, report = load_clean_sales(filters)
    if df.empty:
        return {"summary": {"rows": 0, "cleaning": report}, "bar": {}, "pie": {},
                "line": {}, "scatter": {"points": []}}
    return {
        "summary": summary(df, report),
        "bar": bar_chart(df),
        "pie": pie_chart(df),
        "line": line_chart(df),
        "scatter": scatter_chart(df),
    }
