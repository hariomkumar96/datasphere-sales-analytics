"""Datasphere Sales Analytics - Flask application."""
import csv
import io
import os
from datetime import date, datetime
from functools import wraps

import pandas as pd
from dotenv import load_dotenv
from flask import (Flask, flash, jsonify, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

from database import get_connection, init_schema, query  # noqa: E402
import ml_model  # noqa: E402
import report as sales_report  # noqa: E402

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-only-change-me")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  MAX_CONTENT_LENGTH=5 * 1024 * 1024)  # 5 MB upload limit

REQUIRED_UPLOAD_COLS = ["Order_ID", "Order_Date", "City", "State", "Category", "Product",
                        "Quantity_Sold", "Unit_Price_INR", "Discount_Percent",
                        "Revenue_INR", "Profit_INR", "Stock_Level"]


# ---------- auth helpers ----------

def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Please log in first."}), 401
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


@app.context_processor
def inject_user():
    return {"current_user_name": session.get("user_name")}


# ---------- pages ----------

@app.route("/")
def index():
    return redirect(url_for("dashboard") if "user_id" in session else url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        errors = []
        if len(full_name) < 2:
            errors.append("Please enter your full name.")
        if "@" not in email or "." not in email.split("@")[-1]:
            errors.append("Please enter a valid email address.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if password != confirm:
            errors.append("Passwords do not match.")
        if not errors and query("SELECT id FROM users WHERE email=%s", (email,)):
            errors.append("An account with this email already exists.")
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("register.html", form=request.form), 400
        query("INSERT INTO users (full_name, email, password_hash) VALUES (%s,%s,%s)",
              (full_name, email, generate_password_hash(password)), fetch=False)
        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        rows = query("SELECT id, full_name, password_hash FROM users WHERE email=%s", (email,))
        if not rows or not check_password_hash(rows[0]["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html", email=email), 401
        session.clear()
        session["user_id"] = rows[0]["id"]
        session["user_name"] = rows[0]["full_name"]
        flash(f"Welcome back, {rows[0]['full_name']}!", "success")
        nxt = request.args.get("next", "")
        return redirect(nxt if nxt.startswith("/") else url_for("dashboard"))
    return render_template("login.html", email="")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


@app.route("/predict")
@login_required
def predict_page():
    return render_template("predict.html")


@app.route("/report")
@login_required
def report_page():
    return render_template("report.html")


@app.route("/api/report")
@login_required
def api_report():
    """Cleaned sales data shaped for bar, pie, line and scatter charts."""
    filters = {k: request.args.get(k, "").strip() for k in ["city", "category", "start", "end"]}
    try:
        return jsonify(sales_report.build_report(filters))
    except Exception as e:  # return a readable message instead of a 500 page
        app.logger.exception("report failed")
        return jsonify({"error": f"Could not build report: {e}"}), 500


# ---------- dashboard API ----------

def _filters():
    """Read City, Category and date range from the query string."""
    clauses, params = [], []
    city = request.args.get("city", "").strip()
    category = request.args.get("category", "").strip()
    start = request.args.get("start", "").strip()
    end = request.args.get("end", "").strip()
    if city:
        clauses.append("city=%s"); params.append(city)
    if category:
        clauses.append("category=%s"); params.append(category)
    if start:
        clauses.append("order_date>=%s"); params.append(start)
    if end:
        clauses.append("order_date<=%s"); params.append(end)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


@app.route("/api/filters")
@login_required
def api_filters():
    cities = [r["city"] for r in query("SELECT DISTINCT city FROM sales ORDER BY city")]
    cats = [r["category"] for r in query("SELECT DISTINCT category FROM sales ORDER BY category")]
    rng = query("SELECT MIN(order_date) AS mn, MAX(order_date) AS mx FROM sales")[0]
    return jsonify({"cities": cities, "categories": cats,
                    "min_date": str(rng["mn"]), "max_date": str(rng["mx"])})


@app.route("/api/dashboard")
@login_required
def api_dashboard():
    where, params = _filters()
    kpi = query(f"""SELECT COALESCE(SUM(revenue_inr),0) AS revenue,
                           COALESCE(SUM(profit_inr),0) AS profit,
                           COUNT(*) AS orders,
                           COALESCE(AVG(discount_percent),0) AS avg_discount
                    FROM sales {where}""", params)[0]

    monthly = query(f"""SELECT DATE_FORMAT(order_date, %s) AS month,
                               ROUND(SUM(revenue_inr),2) AS revenue,
                               ROUND(SUM(profit_inr),2) AS profit
                        FROM sales {where} GROUP BY month ORDER BY month""",
                    ["%Y-%m"] + params)

    by_cat = query(f"""SELECT category, ROUND(SUM(revenue_inr),2) AS revenue,
                              ROUND(SUM(profit_inr),2) AS profit
                       FROM sales {where} GROUP BY category ORDER BY revenue DESC""", params)

    top_cities = query(f"""SELECT city, ROUND(SUM(revenue_inr),2) AS revenue
                           FROM sales {where} GROUP BY city
                           ORDER BY revenue DESC LIMIT 10""", params)

    # Scatter points for interactive discount vs margin chart (sampled)
    scatter = query(f"""SELECT discount_percent AS discount,
                               ROUND(profit_inr/NULLIF(revenue_inr,0)*100,2) AS margin
                        FROM sales {where} ORDER BY RAND() LIMIT 400""", params)

    return jsonify({
        "kpi": {
            "revenue": float(kpi["revenue"]), "profit": float(kpi["profit"]),
            "orders": int(kpi["orders"]), "avg_discount": round(float(kpi["avg_discount"]), 2),
        },
        "monthly": [{"month": r["month"], "revenue": float(r["revenue"]),
                     "profit": float(r["profit"])} for r in monthly],
        "by_category": [{"category": r["category"], "revenue": float(r["revenue"]),
                         "profit": float(r["profit"])} for r in by_cat],
        "top_cities": [{"city": r["city"], "revenue": float(r["revenue"])} for r in top_cities],
        "scatter": [{"x": float(r["discount"]), "y": float(r["margin"] or 0)} for r in scatter],
    })


@app.route("/api/charts")
@login_required
def api_charts():
    """Matplotlib/Seaborn statistical charts, rendered server-side as Base64 PNG."""
    where, params = _filters()
    rows = query(f"""SELECT order_id, order_date, city, state, category, product,
                            quantity_sold, unit_price_inr, discount_percent,
                            revenue_inr, profit_inr, stock_level
                     FROM sales {where}""", params)
    df = pd.DataFrame(rows)
    if df.empty:
        return jsonify({"charts": {}})
    df.columns = ["Order_ID", "Order_Date", "City", "State", "Category", "Product",
                  "Quantity_Sold", "Unit_Price_INR", "Discount_Percent",
                  "Revenue_INR", "Profit_INR", "Stock_Level"]
    for c in ["Quantity_Sold", "Unit_Price_INR", "Discount_Percent", "Revenue_INR", "Profit_INR"]:
        df[c] = df[c].astype(float)
    return jsonify({"charts": ml_model.statistical_charts(df)})


# ---------- prediction API ----------

@app.route("/api/model-info")
@login_required
def api_model_info():
    try:
        r2, rows = ml_model.model_info()
        return jsonify({"r2": r2, "trained_on": rows})
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 400


@app.route("/api/predict", methods=["POST"])
@login_required
def api_predict():
    data = request.get_json(silent=True) or {}
    try:
        city = data["city"]
        category = data["category"]
        product = data["product"]
        quantity = int(data["quantity"])
        unit_price = float(data["unit_price"])
        discount = float(data["discount"])
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Please fill in all fields with valid numbers."}), 400
    if quantity < 1 or unit_price <= 0 or not (0 <= discount <= 100):
        return jsonify({"error": "Quantity must be ≥ 1, price > 0 and discount 0–100%."}), 400

    state = ml_model.CITY_STATE.get(city, "")
    rev, prof = ml_model.predict_one(city, state, category, product, quantity, unit_price, discount)
    query("""INSERT INTO predictions (user_id, city, state, category, product, quantity_sold,
             unit_price_inr, discount_percent, predicted_revenue, predicted_profit)
             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
          (session["user_id"], city, state, category, product, quantity,
           unit_price, discount, rev, prof), fetch=False)
    return jsonify({"predicted_revenue": round(rev, 2), "predicted_profit": round(prof, 2)})


@app.route("/api/predictions")
@login_required
def api_predictions():
    rows = query("""SELECT id, city, category, product, quantity_sold, unit_price_inr,
                           discount_percent, predicted_revenue, predicted_profit, created_at
                    FROM predictions WHERE user_id=%s ORDER BY created_at DESC, id DESC LIMIT 50""",
                 (session["user_id"],))
    for r in rows:
        r["created_at"] = r["created_at"].strftime("%Y-%m-%d %H:%M")
        for k in ["unit_price_inr", "discount_percent", "predicted_revenue", "predicted_profit"]:
            r[k] = float(r[k])
    return jsonify({"history": rows})


@app.route("/api/upload-predict", methods=["POST"])
@login_required
def api_upload_predict():
    """Upload a sales CSV, predict revenue and profit for every row, and return results."""
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith(".csv"):
        return jsonify({"error": "Please upload a .csv file."}), 400
    try:
        df = pd.read_csv(io.BytesIO(f.read()))
    except Exception:
        return jsonify({"error": "Could not read the CSV. Check the file format."}), 400
    df.columns = [c.strip() for c in df.columns]

    # Required fields for prediction (Revenue/Profit are optional: used to show accuracy)
    needed = ["City", "Category", "Product", "Quantity_Sold", "Unit_Price_INR", "Discount_Percent"]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        return jsonify({"error": f"Missing columns: {', '.join(missing)}"}), 400
    if df.empty:
        return jsonify({"error": "The file has no rows."}), 400
    if len(df) > 50000:
        return jsonify({"error": "Please upload at most 50,000 rows."}), 400

    try:
        df = df.dropna(subset=needed).copy()
        df["Quantity_Sold"] = pd.to_numeric(df["Quantity_Sold"]).astype(int)
        df["Unit_Price_INR"] = pd.to_numeric(df["Unit_Price_INR"]).astype(float)
        df["Discount_Percent"] = pd.to_numeric(df["Discount_Percent"]).astype(float)
        if (df["Quantity_Sold"] < 1).any() or (df["Unit_Price_INR"] <= 0).any():
            return jsonify({"error": "Quantity must be ≥ 1 and price must be > 0 on every row."}), 400
        pred = ml_model.predict_rows(df)
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 400
    except Exception:
        return jsonify({"error": "Some values are invalid. Check numeric columns."}), 400

    # Accuracy against actual values, if the file includes them
    actual_metrics = None
    if "Revenue_INR" in df.columns and "Profit_INR" in df.columns:
        from sklearn.metrics import r2_score
        try:
            actual_metrics = {
                "revenue_r2": round(float(r2_score(pred["Revenue_INR"].astype(float),
                                                   pred["predicted_revenue"])), 4),
                "profit_r2": round(float(r2_score(pred["Profit_INR"].astype(float),
                                                  pred["predicted_profit"])), 4),
            }
        except Exception:
            actual_metrics = None

    # Save each uploaded prediction to the history table
    rows_to_save = [(session["user_id"], r.City, ml_model.CITY_STATE.get(r.City, ""), r.Category, r.Product,
                     int(r.Quantity_Sold), float(r.Unit_Price_INR), float(r.Discount_Percent),
                     float(r.predicted_revenue), float(r.predicted_profit))
                    for r in pred.itertuples(index=False)]
    conn = get_connection()
    cur = conn.cursor()
    cur.executemany("""INSERT INTO predictions (user_id, city, state, category, product,
                       quantity_sold, unit_price_inr, discount_percent,
                       predicted_revenue, predicted_profit) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    rows_to_save)
    conn.commit()
    cur.close()
    conn.close()

    preview = pred.head(200)[["City", "Category", "Product", "Quantity_Sold",
                              "Unit_Price_INR", "Discount_Percent",
                              "predicted_revenue", "predicted_profit"]]
    return jsonify({
        "rows": len(pred),
        "total_predicted_revenue": round(float(pred["predicted_revenue"].sum()), 2),
        "total_predicted_profit": round(float(pred["predicted_profit"].sum()), 2),
        "accuracy": actual_metrics,
        "preview": preview.to_dict(orient="records"),
    })


@app.route("/api/sample-template")
@login_required
def sample_template():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["City", "Category", "Product", "Quantity_Sold", "Unit_Price_INR", "Discount_Percent"])
    w.writerow(["Mumbai", "Electronics", "Smartphone", 5, 25000, 10])
    w.writerow(["Delhi", "Grocery", "Rice", 20, 900, 5])
    return app.response_class(buf.getvalue(), mimetype="text/csv",
                              headers={"Content-Disposition": "attachment; filename=sample_upload.csv"})


@app.errorhandler(413)
def too_big(_):
    return jsonify({"error": "File is larger than 5 MB."}), 413


if __name__ == "__main__":
    init_schema()
    if not query("SELECT COUNT(*) AS n FROM sales")[0]["n"]:
        print("No sales data yet - run: python generate_data.py")
    app.run(host="127.0.0.1", port=5000, debug=True)
