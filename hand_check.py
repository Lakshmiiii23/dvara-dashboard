"""Check one KPI by hand: PAR30 for Odisha in October 2025, rebuilt from the RAW CSVs with plain pandas
(no DuckDB, no SQL from the pipeline), then compared with the warehouse number that the dashboard shows.
   python hand_check.py
"""
import sys
import duckdb
import numpy as np
import pandas as pd

STATE, MONTH_END = "Odisha", pd.Timestamp("2025-10-31")
loans = pd.read_csv("data/loans.csv", parse_dates=["disbursement_date"])
rep = pd.read_csv("data/repayments.csv", parse_dates=["repayment_date"])

# 1. clean the payments the same way the pipeline's rules say (written again from scratch here)
rep = rep.drop_duplicates()                                                   # exact duplicates
rep["amt"] = np.where(rep.source_system == "MIS_CG_V2", rep.amount / 100, rep.amount)   # paise -> rupees
rep = rep.merge(loans[["loan_id", "disbursement_date", "total_payable"]], on="loan_id")  # drops orphans
rep = rep[(rep.amt > 0) & (rep.repayment_date >= rep.disbursement_date) & (rep.amt <= rep.total_payable + 0.005)]

# 2. Odisha loans on the book at 31 Oct 2025
d = loans[(loans.state == STATE) & (loans.disbursement_date <= MONTH_END)].copy()
ms = MONTH_END.to_period("M")
d["mob"] = (ms.year - d.disbursement_date.dt.year) * 12 + (ms.month - d.disbursement_date.dt.month)
p = rep[rep.repayment_date <= MONTH_END].groupby("loan_id").amt.sum()
p_oct = rep[(rep.repayment_date >= "2025-10-01") & (rep.repayment_date <= MONTH_END)].groupby("loan_id").amt.sum()
d["paid"] = d.loan_id.map(p).fillna(0)
d["paid_oct"] = d.loan_id.map(p_oct).fillna(0)
d = d[(d.mob <= d.tenure_months + 6) & (d.paid - d.paid_oct < d.total_payable - 0.005)]   # still on the book

# 3. days past due and outstanding principal
due_n = np.minimum(d.mob, d.tenure_months)
paid_full = np.minimum(np.floor((d.paid + 0.005) / d.instalment_amount), d.tenure_months)
next_due = d.disbursement_date.values.astype("datetime64[M]") + (paid_full + 1).astype(int).values.astype("timedelta64[M]") \
    + (d.disbursement_date.dt.day.values - 1).astype("timedelta64[D]")
d["dpd"] = np.where(paid_full < due_n, (MONTH_END.to_datetime64() - next_due) / np.timedelta64(1, "D"), 0)
d["out"] = d.disbursed_amount * (1 - np.minimum(d.paid, d.total_payable) / d.total_payable)

num = d.loc[d.dpd > 30, "out"].sum()
den = d.out.sum()
hand = num / den

con = duckdb.connect("data/warehouse.duckdb", read_only=True)
m_num, m_den = con.execute("select sum(par30_amt), sum(outstanding) from marts.kpi_monthly where state = ? and month_end = ?",
                           [STATE, str(MONTH_END.date())]).fetchone()
print(f"HAND check  PAR30 ({STATE}, Oct 2025) = {num:,.2f} / {den:,.2f} = {hand:.6%}")
print(f"WAREHOUSE   PAR30                     = {m_num:,.2f} / {m_den:,.2f} = {m_num / m_den:.6%}")
good = abs(hand - m_num / m_den) < 1e-9
print("MATCH" if good else "MISMATCH")
sys.exit(0 if good else 1)
