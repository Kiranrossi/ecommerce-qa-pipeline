markdown# E-Commerce Receipt & Merchant Data QA Pipeline

A end-to-end data quality assurance pipeline that simulates a real-world
e-commerce data operations workflow — extracting structured fields from
raw order confirmation emails, storing them in a database, running
multi-layer validation checks, monitoring merchant volume trends, and
generating a formatted Excel QA report for analyst review.

---

## Project Structure
ecommerce_qa_pipeline/

│

├── data/

│   ├── raw_emails/            # 120 simulated order confirmation emails (.txt)

│   ├── extracted_records.csv  # Structured data extracted via Regex

│   ├── pipeline.db            # SQLite database (orders table)

│   ├── qa_issues.csv          # All flagged QA issues with severity + resolution

│   ├── trend_report.csv       # Week-over-week volume per merchant

│   └── trend_alerts.csv       # Merchants with significant volume spikes/drops

│

├── output/

│   └── QA_Report.xlsx         # Final formatted Excel report (3 sheets)

│

├── generate_data.py           # Phase 1 — Generates 120 dummy order emails

├── extract_data.py            # Phase 2 — Regex extraction → CSV

├── load_to_db.py              # Phase 3 — Loads CSV into SQLite

├── qa_validation.py           # Phase 4 — Multi-layer QA checks

├── trend_monitoring.py        # Phase 5 — Week-over-week trend analysis

├── generate_report.py         # Phase 6 — Excel QA report generator

└── README.md

---

## Tech Stack

| Tool | Purpose |
|---|---|
| Python | Core language |
| Pandas | Data manipulation and validation |
| Regex (`re`) | Field extraction from unstructured email text |
| SQLite (`sqlite3`) | Structured storage and SQL querying |
| openpyxl | Excel report generation with formatting |
| Jupyter / VS Code | Development environment |

---

## Pipeline Phases

### Phase 1 — Data Generation
Generates 120 realistic order confirmation emails across 10 merchants
and 8 expense categories. Deliberately injects 20 anomalies including
null merchants, negative totals, future dates, missing categories, and
incorrect tax amounts to simulate real vendor data quality issues.

### Phase 2 — Regex Extraction
Reads each email file and uses targeted regex patterns to extract 6
structured fields: `order_id`, `date`, `merchant`, `expense_category`,
`order_total`, `tax`. Outputs a clean CSV with proper data types.

### Phase 3 — SQLite Storage
Loads the extracted CSV into a local SQLite database with an ingestion
timestamp. Runs SQL verification queries to confirm record counts,
null distributions, and suspicious values before proceeding.

### Phase 4 — Multi-Layer QA Validation
Runs 3 layers of checks against the database:

- **Layer 1 — Schema Checks**: Null fields, missing required values
- **Layer 2 — Business Rule Checks**: Negative totals, future dates,
  zero-value orders, incorrect GST tax rate (expected ~18%)
- **Layer 3 — Consistency Checks**: Merchant-category mismatches,
  duplicate order IDs

Each issue is logged with a check name, severity (High/Medium/Low),
human-readable description, and a recommended resolution action.

### Phase 5 — Trend Monitoring
Aggregates order volume and revenue per merchant per ISO week.
Computes week-over-week percentage change and flags any merchant
showing a spike or drop exceeding 50% vs the prior week.
Outputs both a full weekly table and an alerts-only CSV.

### Phase 6 — Excel QA Report
Generates a professional 3-sheet Excel workbook using `openpyxl`:
- **QA Issues** — All flagged records with color-coded severity cells
- **Trend Alerts** — Volume spike/drop alerts per merchant per week
- **Executive Summary** — Aggregate counts and issue breakdown by type

---

## Results (Sample Run)

- **120 records** processed across 10 merchants
- **20 QA issues** flagged (14 High, 6 Medium)
- **33 trend alerts** generated across all merchants
- **0 consistency mismatches** (merchant-category mapping clean)

---

## How to Run

```bash
# Install dependencies
pip install pandas openpyxl

# Run each phase in order
python generate_data.py
python extract_data.py
python load_to_db.py
python qa_validation.py
python trend_monitoring.py
python generate_report.py

# Output report is at: output/QA_Report.xlsx
```

---

## Skills Demonstrated

- Unstructured text parsing with Regex
- ETL pipeline design (Extract → Transform → Load)
- SQL querying and aggregation with SQLite
- Data validation framework design (schema + business rules + consistency)
- Anomaly detection (threshold-based flagging)
- Time-series trend monitoring (week-over-week)
- Automated Excel report generation with conditional formatting
