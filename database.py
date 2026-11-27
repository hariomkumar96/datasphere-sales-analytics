"""MySQL connection helpers for Datasphere Sales Analytics."""
import os

import mysql.connector
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", 3306)),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "datasphere_analytics"),
}


def get_connection():
    """Return a new MySQL connection using the settings from .env."""
    return mysql.connector.connect(**DB_CONFIG)


def query(sql, params=None, fetch=True):
    """Run a query and return rows as dictionaries (or None for writes)."""
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params or ())
        if fetch:
            rows = cur.fetchall()
            cur.close()
            return rows
        conn.commit()
        last_id = cur.lastrowid
        cur.close()
        return last_id
    finally:
        conn.close()


def init_schema():
    """Create the database and tables from schema.sql if they do not exist."""
    base = {k: v for k, v in DB_CONFIG.items() if k != "database"}
    conn = mysql.connector.connect(**base)
    cur = conn.cursor()
    with open(os.path.join(os.path.dirname(__file__), "schema.sql"), encoding="utf-8") as f:
        script = f.read()
    statements = []
    for statement in script.split(";"):
        # strip leading SQL comment lines, keep the statement itself
        lines = [ln for ln in statement.splitlines() if not ln.strip().startswith("--")]
        stmt = "\n".join(lines).strip()
        if stmt:
            statements.append(stmt)
    for stmt in statements:
        if stmt.upper().startswith("USE "):
            conn.database = DB_CONFIG["database"]
            continue
        cur.execute(stmt)
    conn.commit()
    cur.close()
    conn.close()
