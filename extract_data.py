import os
import re
import pandas as pd

# ─────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────
RAW_EMAILS_FOLDER = "data/raw_emails"
OUTPUT_CSV = "data/extracted_records.csv"

# ─────────────────────────────────────────
# REGEX PATTERNS
# Each pattern targets one specific line in the email.
# The () parentheses capture the value we want to keep.
# ─────────────────────────────────────────
PATTERNS = {
    "order_id":         r"Order ID\s*:\s*(ORD-\d+)",
    "date":             r"Date\s*:\s*(\d{4}-\d{2}-\d{2})",
    "merchant":         r"Merchant\s*:\s*(.+)",
    "expense_category": r"Category\s*:\s*(.+)",
    "order_total":      r"Order Total\s*:\s*Rs\.\s*([\d.\-]+)",
    "tax":              r"Tax \(GST\)\s*:\s*Rs\.\s*([\d.\-]+)",
}

# ─────────────────────────────────────────
# FUNCTION: Extract one record from one email file
# ─────────────────────────────────────────
def extract_fields(filepath):
    """
    Read a single email .txt file and extract
    all 6 fields using regex patterns.
    Returns a dictionary with the extracted values.
    """
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    record = {}
    record["source_file"] = os.path.basename(filepath)  # track which file this came from

    for field, pattern in PATTERNS.items():
        match = re.search(pattern, content)

        if match:
            raw_value = match.group(1).strip()  # .strip() removes leading/trailing spaces
            record[field] = raw_value if raw_value != "" else None  # treat empty string as None
        else:
            record[field] = None  # field not found at all — store as None (missing)

    return record

# ─────────────────────────────────────────
# FUNCTION: Convert numeric fields to proper types
# Right now everything is a string. We need
# order_total and tax to be actual numbers.
# ─────────────────────────────────────────
def clean_types(df):
    """
    1. Strip known label artifacts that regex accidentally captured
    2. Convert columns to correct data types
    """

    # ── Fix merchant column ──
    # Some rows captured "Category    : Clothing" instead of just the merchant name
    # Keep only values that look like plain merchant names (no colon, no "Rs.")
    def clean_text_field(val):
        if pd.isna(val):
            return None
        val = str(val).strip()
        # If the value contains a colon, it's a mis-captured label line — discard it
        if ":" in val:
            return None
        return val if val != "" else None

    df["merchant"]         = df["merchant"].apply(clean_text_field)
    df["expense_category"] = df["expense_category"].apply(clean_text_field)

    # ── Convert numeric and date fields ──
    df["order_total"] = pd.to_numeric(df["order_total"], errors="coerce")
    df["tax"]         = pd.to_numeric(df["tax"],         errors="coerce")
    df["date"]        = pd.to_datetime(df["date"],       errors="coerce")

    return df

# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────
def main():
    all_records = []

    # Get all .txt files in the raw_emails folder, sorted by name
    email_files = sorted([
        f for f in os.listdir(RAW_EMAILS_FOLDER) if f.endswith(".txt")
    ])

    print(f"Found {len(email_files)} email files. Starting extraction...\n")

    for filename in email_files:
        filepath = os.path.join(RAW_EMAILS_FOLDER, filename)
        record = extract_fields(filepath)
        all_records.append(record)

    # Convert list of dicts → Pandas DataFrame (a table)
    df = pd.DataFrame(all_records)

    # Fix data types
    df = clean_types(df)

    # Save to CSV
    os.makedirs("data", exist_ok=True)
    df.to_csv(OUTPUT_CSV, index=False)

    # ── Print a summary ──
    print("Extraction complete!")
    print(f"Total records : {len(df)}")
    print(f"Columns       : {list(df.columns)}")
    print(f"\nFirst 5 rows preview:")
    print(df.head())
    print(f"\nMissing values per column:")
    print(df.isnull().sum())
    print(f"\nSaved to: {OUTPUT_CSV}")

if __name__ == "__main__":
    main()