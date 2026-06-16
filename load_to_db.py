import sqlite3
import pandas as pd
import os

# ─────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────
CSV_PATH = "data/extracted_records.csv"
DB_PATH  = "data/pipeline.db"        # SQLite database file (created automatically)
TABLE_NAME = "orders"

# ─────────────────────────────────────────
# STEP 1: Load the CSV back into a DataFrame
# ─────────────────────────────────────────
def load_csv(path):
    df = pd.read_csv(path, parse_dates=["date"])
    print(f"Loaded {len(df)} records from CSV.")
    return df

# ─────────────────────────────────────────
# STEP 2: Add a ingestion_timestamp column
# In real pipelines, you always track WHEN
# a record entered your system.
# ─────────────────────────────────────────
def add_metadata(df):
    df["ingested_at"] = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")
    return df

# ─────────────────────────────────────────
# STEP 3: Load into SQLite
# ─────────────────────────────────────────
def load_to_sqlite(df, db_path, table_name):
    # connect() creates the .db file if it doesn't exist
    conn = sqlite3.connect(db_path)

    # if_exists="replace" → drop and recreate the table fresh each run
    # index=False         → don't write the pandas row numbers as a column
    df.to_sql(table_name, conn, if_exists="replace", index=False)

    print(f"Loaded {len(df)} rows into table '{table_name}' in {db_path}")
    conn.close()

# ─────────────────────────────────────────
# STEP 4: Verify — run a few SQL queries
# to confirm the data landed correctly
# ─────────────────────────────────────────
def verify(db_path, table_name):
    conn = sqlite3.connect(db_path)

    print("\n── Total row count ──")
    result = pd.read_sql(f"SELECT COUNT(*) AS total_rows FROM {table_name}", conn)
    print(result.to_string(index=False))

    print("\n── Sample of 5 rows ──")
    result = pd.read_sql(f"SELECT * FROM {table_name} LIMIT 5", conn)
    print(result.to_string(index=False))

    print("\n── Orders per merchant ──")
    result = pd.read_sql(f"""
        SELECT merchant, COUNT(*) AS order_count
        FROM {table_name}
        GROUP BY merchant
        ORDER BY order_count DESC
    """, conn)
    print(result.to_string(index=False))

    print("\n── Null merchant or category rows ──")
    result = pd.read_sql(f"""
        SELECT source_file, order_id, merchant, expense_category
        FROM {table_name}
        WHERE merchant IS NULL OR expense_category IS NULL
    """, conn)
    print(result.to_string(index=False))

    print("\n── Suspicious order totals (zero or negative) ──")
    result = pd.read_sql(f"""
        SELECT source_file, merchant, order_total
        FROM {table_name}
        WHERE order_total <= 0
    """, conn)
    print(result.to_string(index=False))

    conn.close()

# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────
def main():
    df = load_csv(CSV_PATH)
    df = add_metadata(df)
    load_to_sqlite(df, DB_PATH, TABLE_NAME)
    verify(DB_PATH, TABLE_NAME)
    print(f"\nDone! Your database is at: {DB_PATH}")

if __name__ == "__main__":
    main()