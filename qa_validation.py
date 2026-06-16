import sqlite3
import pandas as pd
from datetime import datetime

# ─────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────
DB_PATH    = "data/pipeline.db"
TABLE_NAME = "orders"
OUTPUT_CSV = "data/qa_issues.csv"

# Known correct category for each merchant
# If a record says BookNest sold Electronics — that's a data error
MERCHANT_CATEGORY_MAP = {
    "QuickMart":      "Grocery",
    "TechZone":       "Electronics",
    "FashionHub":     "Clothing",
    "BookNest":       "Books",
    "HomeDecorPlus":  "Home & Living",
    "SportsPeak":     "Sports",
    "BeautyBliss":    "Beauty",
    "FoodieExpress":  "Food & Beverage",
    "GadgetWorld":    "Electronics",
    "PetCorner":      "Pet Supplies",
}

TODAY = pd.Timestamp(datetime.today().date())

# ─────────────────────────────────────────
# LOAD DATA FROM SQLITE
# ─────────────────────────────────────────
def load_data():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql(f"SELECT * FROM {TABLE_NAME}", conn, parse_dates=["date"])
    conn.close()
    print(f"Loaded {len(df)} records from database.\n")
    return df

# ─────────────────────────────────────────
# ISSUE LOGGER
# Every problem found gets appended here
# ─────────────────────────────────────────
issues = []   # list of dicts, one per issue found

def log_issue(source_file, order_id, check_name, severity, description, resolution):
    """Add one QA issue to the issues list."""
    issues.append({
        "source_file":  source_file,
        "order_id":     order_id,
        "check_name":   check_name,
        "severity":     severity,       # High / Medium / Low
        "description":  description,    # What is wrong
        "resolution":   resolution,     # What to do about it
        "flagged_at":   pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
    })

# ═══════════════════════════════════════════
# LAYER 1 — SCHEMA CHECKS
# Is required data present? Are types right?
# ═══════════════════════════════════════════
def check_null_fields(df):
    """Flag any record missing a required field."""
    print("Running Layer 1: Schema Checks...")

    required_fields = {
        "merchant":         ("High",   "Merchant name is missing — cannot attribute this order to any vendor."),
        "expense_category": ("Medium", "Expense category is missing — order cannot be classified for accounting."),
        "order_id":         ("High",   "Order ID is missing — record is untrackable."),
        "date":             ("High",   "Order date is missing — cannot place this record in any time period."),
        "order_total":      ("High",   "Order total is missing — record has no financial value to validate."),
        "tax":              ("Medium", "Tax amount is missing — GST compliance check cannot be performed."),
    }

    for field, (severity, description) in required_fields.items():
        null_rows = df[df[field].isna()]
        for _, row in null_rows.iterrows():
            log_issue(
                source_file = row["source_file"],
                order_id    = row["order_id"],
                check_name  = f"NULL_{field.upper()}",
                severity    = severity,
                description = description,
                resolution  = f"Re-fetch source email and manually extract the '{field}' field. Escalate to vendor if missing at source.",
            )

    print(f"  → {len(issues)} issue(s) found so far after schema checks.")

# ═══════════════════════════════════════════
# LAYER 2 — BUSINESS RULE CHECKS
# Are the values logically valid?
# ═══════════════════════════════════════════
def check_business_rules(df):
    print("\nRunning Layer 2: Business Rule Checks...")
    before = len(issues)

    # ── Rule 1: Order total must be positive ──
    bad_totals = df[df["order_total"] <= 0]
    for _, row in bad_totals.iterrows():
        if row["order_total"] == 0:
            severity    = "Medium"
            description = f"Order total is zero (Rs. 0.00) — likely a failed transaction or data entry error."
            resolution  = "Verify with payment gateway logs. If payment failed, mark record as void."
        else:
            severity    = "High"
            description = f"Order total is negative (Rs. {row['order_total']}) — impossible value indicating corrupted data."
            resolution  = "Flag for immediate review. Check if this is a refund entry incorrectly logged as a new order."

        log_issue(row["source_file"], row["order_id"], "INVALID_ORDER_TOTAL", severity, description, resolution)

    # ── Rule 2: Tax must be approximately 18% of order total ──
    # We allow ±5% tolerance for rounding
    valid = df[(df["order_total"] > 0) & df["tax"].notna()]
    expected_tax = valid["order_total"] * 0.18
    tax_error    = (valid["tax"] - expected_tax).abs() / expected_tax  # relative error

    bad_tax = valid[tax_error > 0.05]   # more than 5% off from expected 18% GST
    for _, row in bad_tax.iterrows():
        actual_pct = round((row["tax"] / row["order_total"]) * 100, 1) if row["order_total"] else 0
        log_issue(
            source_file = row["source_file"],
            order_id    = row["order_id"],
            check_name  = "WRONG_TAX_AMOUNT",
            severity    = "High",
            description = f"Tax is Rs. {row['tax']} on order of Rs. {row['order_total']} — effective rate {actual_pct}%, expected ~18% GST.",
            resolution  = "Recalculate tax as 18% of order total. Investigate if merchant applied incorrect tax slab.",
        )

    # ── Rule 3: Order date must not be in the future ──
    future_dates = df[df["date"] > TODAY]
    for _, row in future_dates.iterrows():
        log_issue(
            source_file = row["source_file"],
            order_id    = row["order_id"],
            check_name  = "FUTURE_ORDER_DATE",
            severity    = "High",
            description = f"Order date {row['date'].date()} is in the future — impossible for a confirmed order.",
            resolution  = "Check source email header timestamp. Likely a timezone or system clock error at vendor end.",
        )

    # ── Rule 4: Order date must not be unreasonably old (before 2020) ──
    old_dates = df[df["date"] < pd.Timestamp("2020-01-01")]
    for _, row in old_dates.iterrows():
        log_issue(
            source_file = row["source_file"],
            order_id    = row["order_id"],
            check_name  = "IMPLAUSIBLE_ORDER_DATE",
            severity    = "Medium",
            description = f"Order date {row['date'].date()} is before 2020 — implausible for this dataset.",
            resolution  = "Verify date format parsing. May be a DD/MM/YYYY vs YYYY-MM-DD mismatch.",
        )

    print(f"  → {len(issues) - before} new issue(s) found in business rule checks.")

# ═══════════════════════════════════════════
# LAYER 3 — CROSS-MERCHANT CONSISTENCY
# Do category and merchant match? Duplicates?
# ═══════════════════════════════════════════
def check_consistency(df):
    print("\nRunning Layer 3: Cross-Merchant Consistency Checks...")
    before = len(issues)

    # ── Check 1: Category must match known merchant ──
    for _, row in df.iterrows():
        merchant = row["merchant"]
        category = row["expense_category"]

        if pd.isna(merchant) or pd.isna(category):
            continue   # already flagged in Layer 1, skip here

        expected_category = MERCHANT_CATEGORY_MAP.get(merchant)

        if expected_category and category != expected_category:
            log_issue(
                source_file = row["source_file"],
                order_id    = row["order_id"],
                check_name  = "CATEGORY_MERCHANT_MISMATCH",
                severity    = "Medium",
                description = f"Merchant '{merchant}' is mapped to '{expected_category}' but record shows '{category}'.",
                resolution  = "Override category to match merchant master data. Flag vendor feed for schema drift.",
            )

    # ── Check 2: Duplicate Order IDs ──
    duplicate_ids = df[df["order_id"].duplicated(keep=False)]
    seen = set()
    for _, row in duplicate_ids.iterrows():
        if row["order_id"] not in seen:
            seen.add(row["order_id"])
            count = (df["order_id"] == row["order_id"]).sum()
            log_issue(
                source_file = row["source_file"],
                order_id    = row["order_id"],
                check_name  = "DUPLICATE_ORDER_ID",
                severity    = "High",
                description = f"Order ID {row['order_id']} appears {count} times — duplicate records detected.",
                resolution  = "De-duplicate by keeping the earliest ingested record. Investigate vendor for double-submission.",
            )

    print(f"  → {len(issues) - before} new issue(s) found in consistency checks.")

# ─────────────────────────────────────────
# SAVE ALL ISSUES TO CSV
# ─────────────────────────────────────────
def save_issues():
    if not issues:
        print("\nNo issues found! Data is clean.")
        return

    issues_df = pd.DataFrame(issues)

    # Add a numeric severity rank for sorting (High first)
    severity_order = {"High": 1, "Medium": 2, "Low": 3}
    issues_df["severity_rank"] = issues_df["severity"].map(severity_order)
    issues_df = issues_df.sort_values("severity_rank").drop(columns="severity_rank")

    issues_df.to_csv(OUTPUT_CSV, index=False)

    print(f"\n── QA Summary ──")
    print(f"Total issues flagged : {len(issues_df)}")
    print(f"Breakdown by severity:")
    print(issues_df["severity"].value_counts().to_string())
    print(f"\nBreakdown by check type:")
    print(issues_df["check_name"].value_counts().to_string())
    print(f"\nIssues saved to: {OUTPUT_CSV}")

# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────
def main():
    df = load_data()
    check_null_fields(df)
    check_business_rules(df)
    check_consistency(df)
    save_issues()

if __name__ == "__main__":
    main()