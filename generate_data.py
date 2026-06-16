import os
import random
from datetime import datetime, timedelta

# ─────────────────────────────────────────
# CONFIG — tweak these if you want more data
# ─────────────────────────────────────────
NUM_EMAILS = 120          # total emails to generate
OUTPUT_FOLDER = "data/raw_emails"   # where to save them

# ─────────────────────────────────────────
# MERCHANT DATA — 10 fake vendors
# ─────────────────────────────────────────
MERCHANTS = [
    {"name": "QuickMart",       "category": "Grocery"},
    {"name": "TechZone",        "category": "Electronics"},
    {"name": "FashionHub",      "category": "Clothing"},
    {"name": "BookNest",        "category": "Books"},
    {"name": "HomeDecorPlus",   "category": "Home & Living"},
    {"name": "SportsPeak",      "category": "Sports"},
    {"name": "BeautyBliss",     "category": "Beauty"},
    {"name": "FoodieExpress",   "category": "Food & Beverage"},
    {"name": "GadgetWorld",     "category": "Electronics"},
    {"name": "PetCorner",       "category": "Pet Supplies"},
]

# ─────────────────────────────────────────
# HELPER FUNCTIONS
# ─────────────────────────────────────────

def random_date(start_days_ago=90):
    """Generate a random date within the last N days."""
    random_offset = random.randint(0, start_days_ago)
    date = datetime.today() - timedelta(days=random_offset)
    return date.strftime("%Y-%m-%d")

def random_order_id():
    """Generate a fake order ID like ORD-482910."""
    return f"ORD-{random.randint(100000, 999999)}"

def random_amount(min_val=50, max_val=15000):
    """Generate a random order total in rupees."""
    return round(random.uniform(min_val, max_val), 2)

def calculate_tax(amount, rate=0.18):
    """Calculate 18% GST on the amount."""
    return round(amount * rate, 2)

def inject_anomaly(email_dict, anomaly_type):
    """
    Deliberately corrupt a record to simulate real-world data problems.
    This is what your QA pipeline will later CATCH and FLAG.
    """
    if anomaly_type == "null_merchant":
        email_dict["merchant"] = ""          # missing merchant name

    elif anomaly_type == "negative_total":
        email_dict["order_total"] = -abs(email_dict["order_total"])  # impossible negative

    elif anomaly_type == "future_date":
        future = datetime.today() + timedelta(days=random.randint(10, 60))
        email_dict["date"] = future.strftime("%Y-%m-%d")  # order date in the future?

    elif anomaly_type == "null_category":
        email_dict["expense_category"] = ""  # missing category

    elif anomaly_type == "zero_total":
        email_dict["order_total"] = 0.00     # zero order — suspicious

    elif anomaly_type == "wrong_tax":
        email_dict["tax"] = round(email_dict["order_total"] * 0.99, 2)  # tax almost = total, clearly wrong

    return email_dict

def build_email_text(record):
    """
    Convert a record dictionary into a realistic-looking
    order confirmation email as plain text.
    """
    email = f"""
From: noreply@{record['merchant'].lower().replace(' ', '')}.com
To: customer@example.com
Subject: Order Confirmation — {record['order_id']}

Dear Customer,

Thank you for your purchase from {record['merchant']}!

Order Details:
--------------
Order ID       : {record['order_id']}
Date           : {record['date']}
Merchant       : {record['merchant']}
Category       : {record['expense_category']}
Order Total    : Rs. {record['order_total']}
Tax (GST)      : Rs. {record['tax']}

Payment Status : Confirmed
Delivery ETA   : 3-5 business days

For any queries, contact support@{record['merchant'].lower().replace(' ', '')}.com

Regards,
{record['merchant']} Team
""".strip()
    return email

# ─────────────────────────────────────────
# ANOMALY SCHEDULE
# Out of 120 emails, we'll inject specific
# anomalies into ~20 of them on purpose.
# ─────────────────────────────────────────
ANOMALY_POOL = (
    ["null_merchant"]   * 4  +
    ["negative_total"]  * 4  +
    ["future_date"]     * 4  +
    ["null_category"]   * 4  +
    ["zero_total"]      * 2  +
    ["wrong_tax"]       * 2
)
random.shuffle(ANOMALY_POOL)

# ─────────────────────────────────────────
# MAIN — GENERATE ALL EMAILS
# ─────────────────────────────────────────

def main():
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)   # create folder if it doesn't exist

    anomaly_index = 0  # track how many anomalies we've injected

    for i in range(1, NUM_EMAILS + 1):

        # Pick a random merchant
        merchant = random.choice(MERCHANTS)

        # Build the base record
        amount = random_amount()
        record = {
            "order_id":         random_order_id(),
            "date":             random_date(),
            "merchant":         merchant["name"],
            "expense_category": merchant["category"],
            "order_total":      amount,
            "tax":              calculate_tax(amount),
        }

        # Inject an anomaly for the first 20 emails
        if anomaly_index < len(ANOMALY_POOL):
            record = inject_anomaly(record, ANOMALY_POOL[anomaly_index])
            anomaly_index += 1

        # Convert to email text
        email_text = build_email_text(record)

        # Save as a .txt file  e.g.  email_001.txt
        filename = os.path.join(OUTPUT_FOLDER, f"email_{str(i).zfill(3)}.txt")
        with open(filename, "w", encoding="utf-8") as f:
            f.write(email_text)

    print(f"Done! Generated {NUM_EMAILS} emails in '{OUTPUT_FOLDER}/'")
    print(f"Anomalies injected: {len(ANOMALY_POOL)} (across the first {len(ANOMALY_POOL)} files)")
    print("These are the problems your QA pipeline will detect later.")

if __name__ == "__main__":
    main()