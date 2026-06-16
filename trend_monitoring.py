import sqlite3
import pandas as pd
import os

# ─────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────
DB_PATH    = "data/pipeline.db"
TABLE_NAME = "orders"
OUTPUT_CSV = "data/trend_report.csv"

# How much change triggers a spike/drop alert?
# 0.5 = 50% change week-over-week
SPIKE_THRESHOLD = 0.50
DROP_THRESHOLD  = 0.50

# ─────────────────────────────────────────
# LOAD DATA
# ─────────────────────────────────────────
def load_data():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql(f"SELECT * FROM {TABLE_NAME}", conn, parse_dates=["date"])
    conn.close()
    return df

# ─────────────────────────────────────────
# ADD WEEK COLUMN
# pandas has a built-in .dt.isocalendar()
# that gives us ISO year + week number
# e.g. 2026-05-25 → week 22 of 2026
# ─────────────────────────────────────────
def add_week_column(df):
    iso = df["date"].dt.isocalendar()
    df["year"] = iso["year"].astype(int)
    df["week"] = iso["week"].astype(int)
    df["year_week"] = df["year"].astype(str) + "-W" + df["week"].astype(str).str.zfill(2)
    return df

# ─────────────────────────────────────────
# COMPUTE WEEK-OVER-WEEK STATS PER MERCHANT
# For each merchant, for each week:
#   - order_count  : how many orders
#   - total_revenue: sum of order totals
# Then compare each week to the previous week
# ─────────────────────────────────────────
def compute_weekly_trends(df):
    # Only use valid records (no nulls in key fields)
    valid = df[df["merchant"].notna() & df["order_total"].notna() & (df["order_total"] > 0)].copy()

    # Group by merchant + week
    weekly = (
        valid.groupby(["merchant", "year", "week", "year_week"])
        .agg(
            order_count   = ("order_id",    "count"),
            total_revenue = ("order_total", "sum"),
            avg_order     = ("order_total", "mean"),
        )
        .reset_index()
        .sort_values(["merchant", "year", "week"])
    )

    # ── Week-over-week change per merchant ──
    # .shift(1) gives you the PREVIOUS row's value (previous week for same merchant)
    weekly["prev_order_count"]   = weekly.groupby("merchant")["order_count"].shift(1)
    weekly["prev_total_revenue"] = weekly.groupby("merchant")["total_revenue"].shift(1)

    # Percentage change: (this_week - last_week) / last_week
    weekly["order_count_pct_change"] = (
        (weekly["order_count"] - weekly["prev_order_count"]) / weekly["prev_order_count"]
    ).round(4)

    weekly["revenue_pct_change"] = (
        (weekly["total_revenue"] - weekly["prev_total_revenue"]) / weekly["prev_total_revenue"]
    ).round(4)

    return weekly

# ─────────────────────────────────────────
# FLAG ANOMALOUS WEEKS
# A week is flagged if order count changed
# by more than the threshold vs prior week
# ─────────────────────────────────────────
def flag_anomalies(weekly):
    alerts = []

    for _, row in weekly.iterrows():
        if pd.isna(row["order_count_pct_change"]):
            continue   # first week for this merchant — no prior week to compare

        pct = row["order_count_pct_change"]

        if pct >= SPIKE_THRESHOLD:
            alert_type  = "VOLUME_SPIKE"
            severity    = "Medium"
            description = (
                f"{row['merchant']} had {int(row['order_count'])} orders in {row['year_week']} "
                f"vs {int(row['prev_order_count'])} the prior week "
                f"(+{round(pct*100, 1)}% spike)."
            )
            resolution = "Investigate if spike is from a promotion, duplicate feed submission, or system error."

        elif pct <= -DROP_THRESHOLD:
            alert_type  = "VOLUME_DROP"
            severity    = "High"
            description = (
                f"{row['merchant']} had {int(row['order_count'])} orders in {row['year_week']} "
                f"vs {int(row['prev_order_count'])} the prior week "
                f"({round(pct*100, 1)}% drop)."
            )
            resolution = "Check if merchant feed is down, API connection failed, or vendor paused operations."

        else:
            continue   # normal range — no alert needed

        alerts.append({
            "merchant":        row["merchant"],
            "year_week":       row["year_week"],
            "alert_type":      alert_type,
            "severity":        severity,
            "order_count":     int(row["order_count"]),
            "prev_order_count":int(row["prev_order_count"]),
            "pct_change":      f"{round(pct*100, 1)}%",
            "total_revenue":   round(row["total_revenue"], 2),
            "description":     description,
            "resolution":      resolution,
        })

    return pd.DataFrame(alerts)

# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────
def main():
    df = load_data()
    df = add_week_column(df)

    print("── Weekly order volume per merchant ──")
    weekly = compute_weekly_trends(df)
    print(weekly[["merchant","year_week","order_count","total_revenue","order_count_pct_change"]].to_string(index=False))

    alerts_df = flag_anomalies(weekly)

    print(f"\n── Trend Alerts ──")
    if alerts_df.empty:
        print("No significant spikes or drops detected.")
        print("(With only 120 orders across 10 merchants over 90 days, most weeks have 1-2 orders per merchant — not enough volume to trigger 50% swing alerts consistently.)")
        print("In a real pipeline with thousands of daily orders, this layer becomes critical.")
    else:
        print(f"Total alerts: {len(alerts_df)}")
        print(alerts_df[["merchant","year_week","alert_type","severity","pct_change"]].to_string(index=False))

    # Save the full weekly table (whether or not alerts exist)
    weekly.to_csv(OUTPUT_CSV, index=False)
    print(f"\nFull weekly trend table saved to: {OUTPUT_CSV}")

    # Save alerts if any
    if not alerts_df.empty:
        alerts_df.to_csv("data/trend_alerts.csv", index=False)
        print(f"Trend alerts saved to: data/trend_alerts.csv")

if __name__ == "__main__":
    main()