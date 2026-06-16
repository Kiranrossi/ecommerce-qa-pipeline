import pandas as pd
import openpyxl
from openpyxl.styles import (
    PatternFill, Font, Alignment, Border, Side
)
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference
import os
from datetime import datetime

# ─────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────
QA_ISSUES_CSV   = "data/qa_issues.csv"
TREND_ALERTS_CSV = "data/trend_alerts.csv"
TREND_REPORT_CSV = "data/trend_report.csv"
OUTPUT_XLSX     = "output/QA_Report.xlsx"

os.makedirs("output", exist_ok=True)

# ─────────────────────────────────────────
# COLOR PALETTE
# ─────────────────────────────────────────
RED    = PatternFill("solid", fgColor="FF4C4C")   # High severity
ORANGE = PatternFill("solid", fgColor="FFA500")   # Medium severity
GREEN  = PatternFill("solid", fgColor="70AD47")   # Low / OK
YELLOW = PatternFill("solid", fgColor="FFD966")   # Header accent
BLUE   = PatternFill("solid", fgColor="2E75B6")   # Sheet header
LIGHT_GRAY = PatternFill("solid", fgColor="F2F2F2")  # Alternating rows

WHITE_FONT  = Font(color="FFFFFF", bold=True, size=11)
BLACK_FONT  = Font(color="000000", size=10)
BOLD_BLACK  = Font(color="000000", bold=True, size=10)
TITLE_FONT  = Font(color="FFFFFF", bold=True, size=13)

CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT   = Alignment(horizontal="left",   vertical="center", wrap_text=True)

THIN_BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"),  bottom=Side(style="thin")
)

# ─────────────────────────────────────────
# HELPER: Write a styled header row
# ─────────────────────────────────────────
def write_header(ws, columns, row=1, fill=BLUE, font=WHITE_FONT):
    for col_idx, col_name in enumerate(columns, start=1):
        cell = ws.cell(row=row, column=col_idx, value=col_name)
        cell.fill   = fill
        cell.font   = font
        cell.alignment = CENTER
        cell.border = THIN_BORDER

# ─────────────────────────────────────────
# HELPER: Auto-size all columns in a sheet
# ─────────────────────────────────────────
def auto_size_columns(ws, min_width=12, max_width=50):
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max(max_len + 2, min_width), max_width)

# ─────────────────────────────────────────
# SHEET 1: QA Issues
# ─────────────────────────────────────────
def write_qa_issues_sheet(wb, df):
    ws = wb.create_sheet("QA Issues")
    ws.sheet_view.showGridLines = False

    # ── Title banner ──
    ws.merge_cells("A1:G1")
    title_cell = ws["A1"]
    title_cell.value     = f"QA Issues Report — Generated {datetime.today().strftime('%Y-%m-%d %H:%M')}"
    title_cell.fill      = BLUE
    title_cell.font      = TITLE_FONT
    title_cell.alignment = CENTER
    ws.row_dimensions[1].height = 28

    # ── Header row ──
    columns = ["Source File", "Order ID", "Check Name", "Severity", "Description", "Resolution", "Flagged At"]
    write_header(ws, columns, row=2)
    ws.row_dimensions[2].height = 22

    # ── Data rows ──
    severity_fill = {"High": RED, "Medium": ORANGE, "Low": GREEN}

    for i, (_, row) in enumerate(df.iterrows(), start=3):
        row_fill = LIGHT_GRAY if i % 2 == 0 else PatternFill("solid", fgColor="FFFFFF")
        sev_fill = severity_fill.get(row.get("severity", ""), PatternFill())

        values = [
            row.get("source_file", ""),
            row.get("order_id", ""),
            row.get("check_name", ""),
            row.get("severity", ""),
            row.get("description", ""),
            row.get("resolution", ""),
            row.get("flagged_at", ""),
        ]

        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=i, column=col_idx, value=val)
            cell.border    = THIN_BORDER
            cell.alignment = LEFT
            cell.font      = BLACK_FONT

            # Color the severity cell specifically
            if col_idx == 4:
                cell.fill = sev_fill
                cell.font = Font(bold=True, size=10, color="FFFFFF" if row.get("severity") == "High" else "000000")
                cell.alignment = CENTER
            else:
                cell.fill = row_fill

        ws.row_dimensions[i].height = 40

    # ── Freeze header rows so they stay visible when scrolling ──
    ws.freeze_panes = "A3"

    auto_size_columns(ws)
    return ws

# ─────────────────────────────────────────
# SHEET 2: Trend Alerts
# ─────────────────────────────────────────
def write_trend_alerts_sheet(wb, df):
    ws = wb.create_sheet("Trend Alerts")
    ws.sheet_view.showGridLines = False

    # Title
    ws.merge_cells("A1:J1")
    c = ws["A1"]
    c.value     = f"Merchant Volume Trend Alerts — Generated {datetime.today().strftime('%Y-%m-%d')}"
    c.fill      = BLUE
    c.font      = TITLE_FONT
    c.alignment = CENTER
    ws.row_dimensions[1].height = 28

    columns = ["Merchant", "Year-Week", "Alert Type", "Severity",
               "Order Count", "Prev Order Count", "% Change",
               "Total Revenue", "Description", "Resolution"]
    write_header(ws, columns, row=2)
    ws.row_dimensions[2].height = 22

    alert_fill = {"VOLUME_SPIKE": ORANGE, "VOLUME_DROP": RED}

    for i, (_, row) in enumerate(df.iterrows(), start=3):
        bg = LIGHT_GRAY if i % 2 == 0 else PatternFill("solid", fgColor="FFFFFF")
        values = [
            row.get("merchant", ""),
            row.get("year_week", ""),
            row.get("alert_type", ""),
            row.get("severity", ""),
            row.get("order_count", ""),
            row.get("prev_order_count", ""),
            row.get("pct_change", ""),
            row.get("total_revenue", ""),
            row.get("description", ""),
            row.get("resolution", ""),
        ]
        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=i, column=col_idx, value=val)
            cell.border    = THIN_BORDER
            cell.alignment = LEFT
            cell.font      = BLACK_FONT

            if col_idx == 3:   # Alert Type column — color by type
                cell.fill      = alert_fill.get(str(val), bg)
                cell.font      = Font(bold=True, size=10, color="FFFFFF")
                cell.alignment = CENTER
            elif col_idx == 4:  # Severity column
                sev_fill = RED if val == "High" else ORANGE
                cell.fill      = sev_fill
                cell.font      = Font(bold=True, size=10, color="FFFFFF" if val == "High" else "000000")
                cell.alignment = CENTER
            elif col_idx == 7:  # % Change — color red if drop, orange if spike
                cell.alignment = CENTER
                cell.font      = BOLD_BLACK
                cell.fill      = bg
            else:
                cell.fill = bg

        ws.row_dimensions[i].height = 40

    ws.freeze_panes = "A3"
    auto_size_columns(ws)

# ─────────────────────────────────────────
# SHEET 3: Executive Summary
# ─────────────────────────────────────────
def write_summary_sheet(wb, qa_df, alerts_df):
    ws = wb.create_sheet("Executive Summary")
    ws.sheet_view.showGridLines = False

    # Title
    ws.merge_cells("A1:D1")
    c = ws["A1"]
    c.value     = "Executive Summary — E-Commerce QA Pipeline"
    c.fill      = BLUE
    c.font      = TITLE_FONT
    c.alignment = CENTER
    ws.row_dimensions[1].height = 28

    # ── Section 1: Overall numbers ──
    ws["A3"] = "PIPELINE OVERVIEW"
    ws["A3"].font      = BOLD_BLACK
    ws["A3"].fill      = YELLOW
    ws["A3"].alignment = CENTER
    ws.merge_cells("A3:D3")

    summary_rows = [
        ("Total Records Processed",    120),
        ("Total QA Issues Found",       len(qa_df)),
        ("High Severity Issues",        len(qa_df[qa_df["severity"] == "High"])),
        ("Medium Severity Issues",      len(qa_df[qa_df["severity"] == "Medium"])),
        ("Trend Alerts Generated",      len(alerts_df)),
        ("Volume Spikes Detected",      len(alerts_df[alerts_df["alert_type"] == "VOLUME_SPIKE"])),
        ("Volume Drops Detected",       len(alerts_df[alerts_df["alert_type"] == "VOLUME_DROP"])),
        ("Report Generated On",         datetime.today().strftime("%Y-%m-%d %H:%M")),
    ]

    for i, (label, value) in enumerate(summary_rows, start=4):
        bg = LIGHT_GRAY if i % 2 == 0 else PatternFill("solid", fgColor="FFFFFF")

        label_cell = ws.cell(row=i, column=1, value=label)
        label_cell.font      = BOLD_BLACK
        label_cell.fill      = bg
        label_cell.border    = THIN_BORDER
        label_cell.alignment = LEFT
        ws.merge_cells(f"A{i}:C{i}")

        val_cell = ws.cell(row=i, column=4, value=value)
        val_cell.font      = BLACK_FONT
        val_cell.fill      = bg
        val_cell.border    = THIN_BORDER
        val_cell.alignment = CENTER

    # ── Section 2: Issues by check type ──
    start_row = len(summary_rows) + 6

    ws.cell(row=start_row, column=1, value="ISSUES BY CHECK TYPE").font = BOLD_BLACK
    ws.cell(row=start_row, column=1).fill      = YELLOW
    ws.cell(row=start_row, column=1).alignment = CENTER
    ws.merge_cells(f"A{start_row}:D{start_row}")

    write_header(ws, ["Check Type", "Count", "Severity", "% of Total"], row=start_row+1)

    check_counts = qa_df["check_name"].value_counts()
    sev_map = qa_df.groupby("check_name")["severity"].first()

    for j, (check, count) in enumerate(check_counts.items(), start=start_row+2):
        bg = LIGHT_GRAY if j % 2 == 0 else PatternFill("solid", fgColor="FFFFFF")
        sev  = sev_map.get(check, "")
        pct  = f"{round(count / len(qa_df) * 100, 1)}%"

        for col_idx, val in enumerate([check, count, sev, pct], start=1):
            cell = ws.cell(row=j, column=col_idx, value=val)
            cell.border    = THIN_BORDER
            cell.font      = BLACK_FONT
            cell.alignment = CENTER if col_idx > 1 else LEFT

            if col_idx == 3:
                cell.fill = RED if val == "High" else ORANGE
                cell.font = Font(bold=True, size=10, color="FFFFFF" if val == "High" else "000000")
            else:
                cell.fill = bg

    auto_size_columns(ws)

# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────
def main():
    qa_df     = pd.read_csv(QA_ISSUES_CSV)
    alerts_df = pd.read_csv(TREND_ALERTS_CSV)

    # Create workbook — delete default empty sheet
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    print("Building Sheet 1: QA Issues...")
    write_qa_issues_sheet(wb, qa_df)

    print("Building Sheet 2: Trend Alerts...")
    write_trend_alerts_sheet(wb, alerts_df)

    print("Building Sheet 3: Executive Summary...")
    write_summary_sheet(wb, qa_df, alerts_df)

    wb.save(OUTPUT_XLSX)
    print(f"\nReport saved to: {OUTPUT_XLSX}")
    print("Open it in Excel or Google Sheets to see the full formatted report.")

if __name__ == "__main__":
    main()