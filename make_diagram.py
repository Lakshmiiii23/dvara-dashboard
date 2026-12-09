"""Draw the star schema ERD with matplotlib -> docs/schema_diagram.png (no Graphviz binary needed)."""
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = pathlib.Path(__file__).resolve().parent / "docs" / "schema_diagram.png"
fig, ax = plt.subplots(figsize=(17, 10.5))
ax.set_xlim(0, 170)
ax.set_ylim(-14, 105)
ax.axis("off")
FACT, DIM, KPI = "#fde68a", "#bfdbfe", "#d1fae5"


def box(x, y, w, title, rows, color, grain=None):
    h = 3.1 * len(rows) + (14 if grain else 10)
    ax.add_patch(FancyBboxPatch((x, y - h), w, h, boxstyle="round,pad=0.3", fc="white", ec="#374151", lw=1.5))
    ax.add_patch(FancyBboxPatch((x, y - 5), w, 5, boxstyle="round,pad=0.3", fc=color, ec="#374151", lw=1.5))
    ax.text(x + w / 2, y - 2.5, title, ha="center", va="center", fontsize=11, fontweight="bold")
    yy = y - 8
    if grain:
        ax.text(x + 1, yy, "GRAIN: " + grain, fontsize=8, style="italic", color="#b45309", va="center")
        yy -= 6
    for r in rows:
        bold = r.startswith("PK") or r.startswith("FK")
        ax.text(x + 1.2, yy, r, fontsize=8.3, va="center", family="monospace", fontweight="bold" if bold else "normal")
        yy -= 3.1
    return (x, y - h, w, h)


dd = box(5, 100, 40, "dim_date", ["PK date_key (yyyymmdd)", "full_date", "year, month", "month_label", "month_start, month_end"], DIM, "1 row per calendar day")
db = box(5, 62, 40, "dim_branch", ["PK branch_key", "branch_code", "branch_name", "state"], DIM, "1 row per branch")
dp = box(125, 100, 42, "dim_product", ["PK product_key", "product"], DIM, "1 row per loan product")
ds = box(125, 68, 42, "dim_borrower_segment", ["PK segment_key", "segment"], DIM, "1 row per borrower segment")
f1 = box(55, 100, 62, "fact_loan_monthly", ["PK loan_id + month_end", "FK date_key -> dim_date", "FK branch_key -> dim_branch", "FK product_key -> dim_product",
         "FK segment_key -> dim_borrower_segment", "cohort_month, months_on_book", "instalments_due_cum / paid_cum",
         "amount_paid_cum, principal_outstanding", "days_past_due", "demand_in_month, paid_in_month", "is_data_gap"],
        FACT, "1 row per loan_id per calendar month")
f2 = box(55, 44, 62, "fact_repayment_txns", ["PK transaction_id", "FK date_key -> dim_date", "FK branch_key -> dim_branch", "FK product_key -> dim_product",
         "FK segment_key -> dim_borrower_segment", "loan_id (degenerate dim)", "channel, channel_group", "amount_inr (rupees)"],
        FACT, "1 row per transaction_id (one payment)")
k = box(5, 30, 40, "kpi_* marts (aggregates)", ["kpi_monthly", "  month x branch x product", "kpi_vintage", "  cohort x months_on_book x state", "kpi_digital", "  month x branch x channel", "branch_month_coverage"], KPI)


def arrow(p, q):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="->", color="#4b5563", lw=1.4))


arrow((55, 92), (45, 95))      # f1 -> date
arrow((55, 86), (45, 58))      # f1 -> branch
arrow((117, 90), (125, 94))    # f1 -> product
arrow((117, 86), (125, 62))    # f1 -> segment
arrow((55, 30), (45, 90))      # f2 -> date
arrow((55, 26), (45, 52))      # f2 -> branch
arrow((117, 30), (125, 90))    # f2 -> product
arrow((117, 26), (125, 56))    # f2 -> segment
ax.text(85, -11, "Star schema: facts (yellow) reference conformed dimensions (blue); KPI marts (green) are additive roll-ups of the facts. "
        "Cleaning happens in staging.* (bad rows go to staging.quarantine).", ha="center", fontsize=9, color="#374151")
ax.set_title("Financial Inclusion Analytics Warehouse - Star Schema (marts)", fontsize=15, fontweight="bold")
fig.savefig(OUT, dpi=140, bbox_inches="tight")
print("saved", OUT)
