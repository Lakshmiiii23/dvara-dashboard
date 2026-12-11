"""Automated data-quality tests.  python tests.py
Two groups:
  RAW tests   - run on the raw tables. They are EXPECTED TO FAIL: each one proves a seeded problem can be detected.
  MART tests  - run on the cleaned warehouse. They must all pass (0 offending rows).
A test is a SQL query that returns the offending rows; 0 rows = pass.
"""
import pathlib
import sys
import duckdb

ROOT = pathlib.Path(__file__).parent
con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"), read_only=True)

RAW = [  # name, seeded problem it detects, sql
    ("raw_repayment_ids_unique", "1 duplicates", "select transaction_id from raw.repayments group by 1 having count(*) > 1"),
    ("raw_no_missing_branch_month", "2 missing month", """with m as (select distinct strftime(repayment_date,'%Y-%m') ym from raw.repayments where repayment_date >= date '2024-02-01'),
        c as (select l.branch_code, strftime(r.repayment_date,'%Y-%m') ym from raw.repayments r join raw.loans l using(loan_id) group by 1,2)
        select b.branch_code, m.ym from (select distinct branch_code from raw.loans) b cross join m left join c using (branch_code, ym) where c.ym is null"""),
    ("raw_unit_consistent", "3 paise", """select r.source_system from raw.repayments r join raw.loans l using (loan_id) where r.amount > 0
        group by 1 having median(r.amount / l.instalment_amount) > 20"""),
    ("raw_loan_ids_exist", "4 orphans", "select r.transaction_id from raw.repayments r left join raw.loans l using (loan_id) where l.loan_id is null"),
    ("raw_no_repayment_before_disbursement", "5 impossible dates", "select r.transaction_id from raw.repayments r join raw.loans l using (loan_id) where r.repayment_date < l.disbursement_date"),
    ("raw_amounts_positive", "6a negatives", "select transaction_id from raw.repayments where amount <= 0"),
    ("raw_payment_not_above_total_payable", "6b overpayment", "select r.transaction_id from raw.repayments r join raw.loans l using (loan_id) where r.amount > l.total_payable and r.source_system <> 'MIS_CG_V2'"),
]
MART = [
    # uniqueness / not null
    ("loans_loan_id_unique", "select loan_id from staging.loans group by 1 having count(*) > 1"),
    ("loans_keys_not_null", "select * from staging.loans where loan_id is null or branch_code is null or disbursement_date is null"),
    ("dim_date_key_unique", "select date_key from marts.dim_date group by 1 having count(*) > 1"),
    ("dim_branch_key_unique", "select branch_key from marts.dim_branch group by 1 having count(*) > 1"),
    ("dim_product_key_unique", "select product_key from marts.dim_product group by 1 having count(*) > 1"),
    ("dim_segment_key_unique", "select segment_key from marts.dim_borrower_segment group by 1 having count(*) > 1"),
    ("fact_txn_id_unique", "select transaction_id from marts.fact_repayment_txns group by 1 having count(*) > 1"),
    ("fact_loan_month_unique", "select loan_id, month_end from marts.fact_loan_monthly group by 1, 2 having count(*) > 1"),
    # every fact row joins to every dimension
    ("txn_branch_fk", "select 1 from marts.fact_repayment_txns f left join marts.dim_branch d using (branch_key) where d.branch_key is null"),
    ("txn_product_fk", "select 1 from marts.fact_repayment_txns f left join marts.dim_product d using (product_key) where d.product_key is null"),
    ("txn_segment_fk", "select 1 from marts.fact_repayment_txns f left join marts.dim_borrower_segment d using (segment_key) where d.segment_key is null"),
    ("txn_date_fk", "select 1 from marts.fact_repayment_txns f left join marts.dim_date d using (date_key) where d.date_key is null"),
    ("txn_loan_exists", "select 1 from marts.fact_repayment_txns f left join staging.loans l using (loan_id) where l.loan_id is null"),
    ("loanmonth_branch_fk", "select 1 from marts.fact_loan_monthly f left join marts.dim_branch d using (branch_key) where d.branch_key is null"),
    ("loanmonth_product_fk", "select 1 from marts.fact_loan_monthly f left join marts.dim_product d using (product_key) where d.product_key is null"),
    ("loanmonth_segment_fk", "select 1 from marts.fact_loan_monthly f left join marts.dim_borrower_segment d using (segment_key) where d.segment_key is null"),
    ("loanmonth_date_fk", "select 1 from marts.fact_loan_monthly f left join marts.dim_date d using (date_key) where d.date_key is null"),
    # accepted values / ranges
    ("channel_accepted_values", "select channel from marts.fact_repayment_txns where channel not in ('UPI','AePS','Bank Transfer','Cash')"),
    ("no_negative_amounts", "select 1 from marts.fact_repayment_txns where amount_inr <= 0"),
    ("no_repayment_before_disbursement", "select 1 from marts.fact_repayment_txns t join staging.loans l using (loan_id) where t.repayment_date < l.disbursement_date"),
    ("single_payment_le_total_payable", "select 1 from marts.fact_repayment_txns t join staging.loans l using (loan_id) where t.amount_inr > l.total_payable + 0.005"),
    ("dpd_not_negative", "select 1 from marts.fact_loan_monthly where days_past_due < 0"),
    ("outstanding_not_negative", "select 1 from marts.fact_loan_monthly where principal_outstanding < 0"),
    ("cumulative_paid_le_total_payable", "select 1 from marts.fact_loan_monthly where amount_paid_cum > total_payable + 0.005"),
    ("instalments_paid_le_due", "select 1 from marts.fact_loan_monthly where instalments_paid_cum > instalments_due_cum"),
    # reconciliation
    ("recon_row_count_raw_vs_mart", """select 1 from (select (select count(*) from (select distinct * from raw.repayments)) a,
        (select count(*) from marts.fact_repayment_txns) + (select count(*) from staging.quarantine) b) where a <> b"""),
    ("recon_amount_raw_vs_mart", """select 1 from (select (select sum(case when source_system='MIS_CG_V2' then amount/100.0 else amount end) from (select distinct * from raw.repayments)) a,
        (select sum(amount_inr) from marts.fact_repayment_txns) + (select sum(amount_inr) from staging.quarantine) b) where abs(a - b) > 0.01"""),
    ("recon_kpi_vs_fact", """select 1 from (select (select sum(outstanding) from marts.kpi_monthly) a,
        (select sum(principal_outstanding) from marts.fact_loan_monthly where not is_data_gap) b) where abs(a - b) > 0.01"""),
    # consistency
    ("par90_le_par30", "select 1 from marts.kpi_monthly where par90_amt > par30_amt"),
    ("median_ticket_similar_across_sources", """select source_system from (select source_system, median(amount_inr) m from staging.repayments group by 1)
        where m > 20 * (select median(amount_inr) from marts.fact_repayment_txns)"""),
    # custom test for problem 2: a branch with no uploads in a month it should have had payments.
    ("branch_month_continuity (known gap)", "select branch_code, month_start from marts.branch_month_coverage where txns = 0"),
]
KNOWN = {"branch_month_continuity (known gap)"}   # cannot be repaired -> reported as WARN and excluded from KPIs

log = ["# Test results\n", "## Raw-layer tests (expected to FAIL - they detect the seeded problems)\n", "| test | detects | offending rows | result |", "|---|---|---|---|"]
ok = True
for name, bug, sql in RAW:
    n = len(con.execute(sql).fetchall())
    log.append(f"| {name} | {bug} | {n:,} | {'CAUGHT' if n else 'MISSED'} |")
    ok &= n > 0
log += ["", f"## Mart-layer tests ({len(MART)} tests, must PASS)\n", "| test | offending rows | result |", "|---|---|---|"]
for name, sql in MART:
    n = len(con.execute(sql).fetchall())
    res = "PASS" if n == 0 else ("WARN (known gap)" if name in KNOWN else "FAIL")
    log.append(f"| {name} | {n:,} | {res} |")
    ok &= res != "FAIL"
(ROOT / "docs" / "test_results.md").write_text("\n".join(log), encoding="utf-8")
print("\n".join(log))
print(f"\n{len(RAW)} raw tests + {len(MART)} mart tests -> {'ALL AS EXPECTED' if ok else 'UNEXPECTED FAILURE'}")
sys.exit(0 if ok else 1)
