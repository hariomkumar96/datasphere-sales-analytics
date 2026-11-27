"""Data preprocessing for Datasphere Sales Analytics.

Steps (in order):
 1. Normalise column names and text (strip spaces, Title Case for City/Category/Product)
 2. Parse dates and numbers; invalid values become NaN
 3. Handle missing values:
      - text columns  -> filled with "Unknown" (or the State lookup for City/State)
      - numeric cols  -> median of the column (robust to outliers)
      - Revenue/Profit can be recomputed from Quantity, Price and Discount when missing
      - rows still missing a key field (Order_Date, Quantity, Price) are dropped
 4. Remove exact duplicates and duplicate Order_IDs
 5. Remove impossible values (quantity < 1, price <= 0, discount outside 0-100)
 6. Flag outliers with the IQR rule (kept, but marked in an `is_outlier` column)
 7. Add derived columns: Year, Month, Profit_Margin_%

Run this file directly to see a cleaning report for the CSV:
    python preprocessing.py
"""
import os

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CSV = os.path.join(BASE_DIR, "data", "India_Sales_Dataset_10000.csv")

NUMERIC_COLS = ["Quantity_Sold", "Unit_Price_INR", "Discount_Percent",
                "Revenue_INR", "Profit_INR", "Stock_Level"]
TEXT_COLS = ["Order_ID", "City", "State", "Category", "Product"]
REQUIRED_KEY_COLS = ["Order_Date", "Quantity_Sold", "Unit_Price_INR"]

CITY_STATE = {
    "Mumbai": "Maharashtra", "Pune": "Maharashtra", "Delhi": "Delhi",
    "Bengaluru": "Karnataka", "Chennai": "Tamil Nadu", "Kolkata": "West Bengal",
    "Hyderabad": "Telangana", "Ahmedabad": "Gujarat", "Jaipur": "Rajasthan",
    "Lucknow": "Uttar Pradesh",
}


def clean_sales_data(raw: pd.DataFrame):
    """Return (clean_df, report_dict). `raw` uses the CSV column names."""
    report = {"input_rows": len(raw)}
    df = raw.copy()

    # 1. column names and text
    df.columns = [c.strip() for c in df.columns]
    for c in TEXT_COLS:
        if c in df.columns:
            df[c] = df[c].astype("string").str.strip()
            if c in ("City", "State", "Category", "Product"):
                df[c] = df[c].str.title()

    # 2. types
    if "Order_Date" in df.columns:
        df["Order_Date"] = pd.to_datetime(df["Order_Date"], errors="coerce")
    for c in NUMERIC_COLS + ["Quantity_Sold"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    report["missing_before"] = {k: int(v) for k, v in df.isna().sum().items() if v > 0}

    # 3. missing values
    if "State" in df.columns and "City" in df.columns:
        df["State"] = df["State"].fillna(df["City"].map(CITY_STATE))
    for c in TEXT_COLS:
        if c in df.columns:
            df[c] = df[c].fillna("Unknown")
    # recompute revenue/profit when missing and the inputs exist
    if {"Quantity_Sold", "Unit_Price_INR", "Discount_Percent"}.issubset(df.columns):
        calc_rev = df["Quantity_Sold"] * df["Unit_Price_INR"] * (1 - df["Discount_Percent"].fillna(0) / 100)
        if "Revenue_INR" in df.columns:
            df["Revenue_INR"] = df["Revenue_INR"].fillna(calc_rev)
    if "Profit_INR" in df.columns and "Revenue_INR" in df.columns:
        # fall back to the dataset's average margin when profit is missing
        margin = (df["Profit_INR"] / df["Revenue_INR"].replace(0, np.nan)).median()
        df["Profit_INR"] = df["Profit_INR"].fillna(df["Revenue_INR"] * margin)
    for c in NUMERIC_COLS:
        if c in df.columns and df[c].isna().any():
            df[c] = df[c].fillna(df[c].median())
    # drop rows with no usable date or no quantity/price
    before = len(df)
    df = df.dropna(subset=[c for c in REQUIRED_KEY_COLS if c in df.columns])
    report["dropped_missing_key"] = before - len(df)

    # 4. duplicates
    before = len(df)
    df = df.drop_duplicates()
    if "Order_ID" in df.columns:
        df = df.drop_duplicates(subset=["Order_ID"], keep="first")
    report["dropped_duplicates"] = before - len(df)

    # 5. impossible values
    before = len(df)
    mask = (df["Quantity_Sold"] >= 1) & (df["Unit_Price_INR"] > 0)
    if "Discount_Percent" in df.columns:
        mask &= df["Discount_Percent"].between(0, 100)
    df = df[mask]
    report["dropped_invalid"] = before - len(df)

    # 6. outliers (flagged, not removed)
    df = df.copy()
    q1, q3 = df["Revenue_INR"].quantile([0.25, 0.75])
    iqr = q3 - q1
    df["is_outlier"] = ((df["Revenue_INR"] < q1 - 1.5 * iqr) | (df["Revenue_INR"] > q3 + 1.5 * iqr))
    report["revenue_outliers_flagged"] = int(df["is_outlier"].sum())

    # 7. derived columns
    df["Year"] = df["Order_Date"].dt.year
    df["Month"] = df["Order_Date"].dt.strftime("%Y-%m")
    df["Profit_Margin_%"] = (df["Profit_INR"] / df["Revenue_INR"].replace(0, np.nan) * 100).round(2)

    df = df.reset_index(drop=True)
    report["output_rows"] = len(df)
    return df, report


def load_and_clean(path=DEFAULT_CSV):
    raw = pd.read_csv(path)
    return clean_sales_data(raw)


if __name__ == "__main__":
    clean, rep = load_and_clean()
    print("=== Cleaning report ===")
    for k, v in rep.items():
        print(f"{k}: {v}")
    print(clean.head(3).to_string())
