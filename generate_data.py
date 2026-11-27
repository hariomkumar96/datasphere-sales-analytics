"""Load the 10,000-row Indian retail sales dataset into MySQL.

Usage:
    python generate_data.py                 # loads data/India_Sales_Dataset_10000.csv
    python generate_data.py --synthetic     # generates a new realistic 10k dataset first

The synthetic mode writes data/datasphere_10k_sales.csv with NumPy/Pandas,
using seasonal trends (festive months boost sales) across major Indian cities.
"""
import argparse
import os

import numpy as np
import pandas as pd

from database import init_schema, get_connection

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CSV = os.path.join(BASE_DIR, "data", "India_Sales_Dataset_10000.csv")
SYNTH_CSV = os.path.join(BASE_DIR, "data", "datasphere_10k_sales.csv")

CITY_STATE = {
    "Mumbai": "Maharashtra", "Pune": "Maharashtra", "Delhi": "Delhi",
    "Bengaluru": "Karnataka", "Chennai": "Tamil Nadu", "Kolkata": "West Bengal",
    "Hyderabad": "Telangana", "Ahmedabad": "Gujarat", "Jaipur": "Rajasthan",
    "Lucknow": "Uttar Pradesh",
}
CATALOG = {
    "Electronics": {"Smartphone": 25000, "Laptop": 60000, "Tablet": 22000,
                    "Smart Watch": 9000, "Headphones": 4000},
    "Fashion": {"Kurta": 1200, "Jeans": 1800, "T-Shirt": 700, "Shoes": 2200, "Jacket": 3000},
    "Home": {"Mixer": 3500, "Chair": 4000, "Table": 6000, "Lamp": 1200, "Cookware": 2500},
    "Grocery": {"Rice": 900, "Sugar": 45, "Tea": 350, "Cooking Oil": 180, "Wheat Flour": 500},
    "Sports": {"Cricket Bat": 2500, "Football": 800, "Badminton Racket": 1500,
               "Yoga Mat": 900, "Gym Gloves": 600},
}
# Festive months (Oct-Nov, Mar for Holi) get a demand boost
SEASON = {1: 0.9, 2: 0.9, 3: 1.1, 4: 0.95, 5: 0.95, 6: 0.9, 7: 0.9, 8: 1.0,
          9: 1.05, 10: 1.35, 11: 1.3, 12: 1.2}


def generate_synthetic(n=10000, seed=42):
    rng = np.random.default_rng(seed)
    dates = pd.to_datetime("2023-01-01") + pd.to_timedelta(rng.integers(0, 1095, n), unit="D")
    cities = rng.choice(list(CITY_STATE), n)
    cats = rng.choice(list(CATALOG), n, p=[0.2, 0.2, 0.2, 0.25, 0.15])
    rows = []
    for i in range(n):
        cat = cats[i]
        product = rng.choice(list(CATALOG[cat]))
        base_price = CATALOG[cat][product]
        price = round(base_price * rng.uniform(0.85, 1.15), 2)
        qty = int(rng.integers(1, 21))
        discount = float(rng.choice([0, 5, 10, 15, 20, 25]))
        season = SEASON[dates[i].month]
        qty = max(1, int(round(qty * season)))
        revenue = round(qty * price * (1 - discount / 100), 2)
        margin = rng.uniform(0.15, 0.45)
        profit = round(revenue * margin, 2)
        rows.append({
            "Order_ID": f"ORD{i + 1:05d}", "Order_Date": dates[i].date().isoformat(),
            "City": cities[i], "State": CITY_STATE[cities[i]], "Category": cat,
            "Product": product, "Quantity_Sold": qty, "Unit_Price_INR": price,
            "Discount_Percent": discount, "Revenue_INR": revenue, "Profit_INR": profit,
            "Stock_Level": int(rng.integers(0, 10000)),
        })
    df = pd.DataFrame(rows)
    df.to_csv(SYNTH_CSV, index=False)
    print(f"Generated {len(df)} rows -> {SYNTH_CSV}")
    return SYNTH_CSV


def load_into_mysql(csv_path):
    df = pd.read_csv(csv_path)
    df.columns = [c.strip() for c in df.columns]
    df["Order_Date"] = pd.to_datetime(df["Order_Date"]).dt.date
    df = df.where(pd.notnull(df), None)
    records = [tuple(r) for r in df[[
        "Order_ID", "Order_Date", "City", "State", "Category", "Product",
        "Quantity_Sold", "Unit_Price_INR", "Discount_Percent", "Revenue_INR",
        "Profit_INR", "Stock_Level"]].itertuples(index=False, name=None)]

    init_schema()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM sales")
    sql = ("INSERT INTO sales (order_id, order_date, city, state, category, product, "
           "quantity_sold, unit_price_inr, discount_percent, revenue_inr, profit_inr, "
           "stock_level) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)")
    for start in range(0, len(records), 1000):
        cur.executemany(sql, records[start:start + 1000])
    conn.commit()
    cur.execute("SELECT COUNT(*) FROM sales")
    count = cur.fetchone()[0]
    cur.close()
    conn.close()
    print(f"Inserted {count} rows into the sales table.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true",
                        help="generate a new synthetic dataset instead of using the uploaded CSV")
    args = parser.parse_args()
    path = generate_synthetic() if args.synthetic else DEFAULT_CSV
    load_into_mysql(path)
