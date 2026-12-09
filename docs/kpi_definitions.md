# KPI definitions

All money is in rupees. Snapshots are taken at month-end from `marts.fact_loan_monthly` (one row per loan per month); payment KPIs use `marts.fact_repayment_txns` (one row per payment). Ratios are always **sum of numerator / sum of denominator** at the level being viewed (never an average of percentages). If the denominator is 0 the KPI is blank.

| KPI | Numerator | Denominator | Edge cases |
|---|---|---|---|
| **PAR30** | Outstanding principal of loans with days past due **> 30** | Total outstanding principal on the book at month-end | Strictly more than 30 days. The whole loan balance counts, not just the overdue instalment. Fully repaid loans have left the book. |
| **PAR90** | Same, with days past due **> 90** | Same | PAR90 is never above PAR30 (tested). Loans leave the book 6 months after maturity (treated as written off). |
| **Collection efficiency** | Per loan-month `min(paid in month, instalment due in month)`, summed | Instalments due in the month (instalment amount x loans whose instalment falls in that month), summed | **Prepayment / extra payment:** anything paid above the instalment due that month is not counted as regular collection (it is reported separately as `extra_collected`), so CE cannot exceed 100%. Branch-months with missing uploads are excluded. |
| **Vintage curve** | Cumulative principal recovered by month *m* after disbursement, for one disbursement-month cohort | Principal disbursed to that cohort | Month 0 = disbursement month. A cohort only shows months that have happened by Dec 2025. Principal recovered = disbursed x (cumulative paid / total payable), capped at 100%. |
| **Digital share (value)** | Rupees paid by UPI + AePS + Bank Transfer in the month | All rupees paid in the month | Amounts after the paise-to-rupee fix; invalid rows (quarantined) are excluded. |
| **Digital share (count)** | Number of digital payments | Number of all payments | One payment = one row. |
| **MoM growth** | Digital value this month / digital value last month - 1 | | The loan book starts from zero in Jan 2024, so early growth rates mostly show the book building up; the dashboard shows MoM from Aug 2024 and YoY from Aug 2025. |
| **YoY growth** | Digital value this month / digital value 12 months earlier - 1 | | Blank when there is no month 12 months earlier. |
| **Average payment size by channel** | Total rupees paid through the channel | Number of payments through the channel | Uses cleaned rupee amounts. Without the paise fix, Kanker's payments would be 100x too large. |

**Days past due (DPD):** payments are applied to instalments oldest first. If the oldest unpaid instalment was due on date D, DPD = month-end - D (0 if nothing is overdue).
**Principal outstanding:** disbursed amount x (1 - cumulative paid / total payable). Loans are flat-rate, so principal and interest are repaid in the same proportion.

**Value checked by hand:** PAR30, Odisha, October 2025 = 30,633,376.40 / 219,004,291.64 = **13.9876%** (`hand_check.py`).
