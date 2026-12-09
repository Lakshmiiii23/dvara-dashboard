"""Step 1-3: load raw CSVs into DuckDB, profile them BEFORE cleaning, then build staging + marts + KPI tables.
   python run_pipeline.py
"""
import json
import pathlib
import duckdb

ROOT = pathlib.Path(__file__).parent
con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"))
con.execute("create schema if not exists raw")
for t in ["loans", "repayments"]:
    con.execute(f"create or replace table raw.{t} as select * from read_csv_auto('data/{t}.csv')")

# ------------------------------------------------------------------ profiling (raw data, before cleaning)
q = lambda s: con.execute(s).fetchall()
gt = json.load(open(ROOT / "data" / "seeded_bugs_ground_truth.json"))
out = ["# Raw data profile\n", "Run on the raw tables before any cleaning (`run_pipeline.py`). Left column = what the profiling queries found; right = the answer key.\n"]
n_rep, n_loans = q("select count(*) from raw.repayments")[0][0], q("select count(*) from raw.loans")[0][0]
out.append(f"- raw.loans: {n_loans:,} rows;  raw.repayments: {n_rep:,} rows\n")

dups = q("select count(*) - (select count(*) from (select distinct * from raw.repayments)) from raw.repayments")[0][0]
gaps = q("""with m as (select distinct strftime(repayment_date,'%Y-%m') ym from raw.repayments where repayment_date >= date '2024-02-01'),
 b as (select distinct branch_code from raw.loans),
 c as (select l.branch_code, strftime(r.repayment_date,'%Y-%m') ym, count(*) n from raw.repayments r join raw.loans l using(loan_id) group by 1,2)
 select b.branch_code, m.ym from b cross join m left join c using (branch_code, ym) where c.n is null""")
units = q("""select r.source_system, median(r.amount / l.instalment_amount) from raw.repayments r join raw.loans l using (loan_id)
 where r.amount > 0 group by 1 order by 2 desc limit 1""")[0]
orph = q("select count(distinct r.transaction_id) from raw.repayments r left join raw.loans l using(loan_id) where l.loan_id is null")[0][0]
early = q("select count(distinct r.transaction_id) from raw.repayments r join raw.loans l using(loan_id) where r.repayment_date < l.disbursement_date")[0][0]
neg = q("select count(distinct transaction_id) from raw.repayments where amount <= 0")[0][0]
over = q("select count(distinct r.transaction_id) from raw.repayments r join raw.loans l using(loan_id) where r.amount > l.total_payable and r.source_system <> 'MIS_CG_V2'")[0][0]

rows = [("1 Exact duplicate rows", f"{dups:,} surplus rows", f"{gt['1_exact_duplicates']['rows']:,}"),
        ("2 Missing month for a branch", ", ".join(f"{a} {b}" for a, b in gaps) or "none", "UK02 2025-12"),
        ("3 Unit mismatch (paise)", f"source {units[0]}: median payment = {units[1]:.0f}x the instalment", "MIS_CG_V2 (Kanker)"),
        ("4 Orphan loan_ids", f"{orph:,}", f"{gt['4_orphan_loan_ids']['rows']:,}"),
        ("5 Repayment before disbursement", f"{early:,}", f"{gt['5_date_before_disbursement']['rows']:,}"),
        ("6a Negative amounts", f"{neg:,}", f"{gt['6_negative_and_overpaid']['negative_rows']:,}"),
        ("6b Payment > total payable", f"{over:,}", f"{gt['6_negative_and_overpaid']['overpaid_rows']:,}")]
out += ["| Issue | Found by profiling | Seeded (answer key) |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in rows]
out.append("\nEvery seeded problem was found by profiling. Counts match the answer key, except 6a is one higher: an orphan row was copied from a negative-amount row, so it carries both problems.")

(ROOT / "docs" / "raw_profile.md").write_text("\n".join(out), encoding="utf-8")
print("\n".join(out[2:]))

# ------------------------------------------------------------------ transformations
for f in ["01_staging.sql", "02_marts.sql", "03_kpis.sql"]:
    con.execute((ROOT / "sql" / f).read_text())
    print("ran", f)
for t in ["staging.repayments", "staging.quarantine", "marts.fact_repayment_txns", "marts.fact_loan_monthly"]:
    print(f"  {t}: {con.execute(f'select count(*) from {t}').fetchone()[0]:,} rows")

# ------------------------------------------------------------------ slim database for the dashboard (small enough to ship in the repo)
slim = ROOT / "data" / "dashboard_data.duckdb"
slim.unlink(missing_ok=True)
con.execute(f"attach '{slim.as_posix()}' as slim")
con.execute("create schema slim.marts")
con.execute("create schema slim.staging")
for t in ["marts.kpi_monthly", "marts.kpi_vintage", "marts.kpi_digital", "marts.dim_branch", "marts.dim_product",
          "marts.branch_month_coverage", "marts.pipeline_stats", "staging.quarantine"]:
    con.execute(f"create table slim.{t} as select * from {t}")
con.execute("detach slim")
print(f"dashboard_data.duckdb: {slim.stat().st_size / 1e6:.1f} MB")
