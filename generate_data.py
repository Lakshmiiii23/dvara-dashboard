"""Generate invented microfinance data (loans + repayment transactions) and seed 6 data problems.
Run:  python generate_data.py      (seed fixed, so output is repeatable)
"""
import json
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
N = 60_000
CUTOFF = np.datetime64("2025-12-31")
JAN24 = np.datetime64("2024-01", "M")

# code, branch, state, state_code, size weight, risk multiplier, digital-adoption offset
BR = [("TN01", "Thanjavur", "Tamil Nadu", "TN", 1.3, .7, .04), ("TN02", "Tiruvarur", "Tamil Nadu", "TN", .9, .85, .04),
      ("TN03", "Pudukkottai", "Tamil Nadu", "TN", .8, .9, .04), ("OD01", "Cuttack", "Odisha", "OD", 1.4, 1.15, -.03),
      ("OD02", "Balasore", "Odisha", "OD", 1.0, 1.1, -.03), ("OD03", "Kendrapara", "Odisha", "OD", .8, 1.2, -.03),
      ("KA01", "Dharwad", "Karnataka", "KA", 1.3, .8, .06), ("KA02", "Haveri", "Karnataka", "KA", .9, .95, .06),
      ("KA03", "Gadag", "Karnataka", "KA", .8, 1.0, .06), ("UK01", "Tehri", "Uttarakhand", "UK", .9, .9, -.02),
      ("UK02", "Pauri", "Uttarakhand", "UK", .8, .95, -.02), ("UK03", "Almora", "Uttarakhand", "UK", .7, 1.0, -.02),
      ("CG01", "Dhamtari", "Chhattisgarh", "CG", 1.1, 1.4, -.05), ("CG02", "Kanker", "Chhattisgarh", "CG", .9, 1.3, -.05),
      ("CG03", "Mahasamund", "Chhattisgarh", "CG", .8, 1.2, -.05)]
br = pd.DataFrame(BR, columns=["code", "name", "state", "sc", "w", "risk", "dig"])
PRODUCTS = ["JLG Micro-Enterprise Loan", "Dairy & Livestock Loan", "Crop Input Loan", "Emergency Microloan"]
SEGMENTS = ["Smallholder Farmer", "Micro-Retailer", "Dairy/Allied Agri", "Daily Wage Household"]
TEN = [[12, 18, 24], [18, 24, 30], [6, 9, 12], [3, 6, 6]]
AMT = [32000, 48000, 26000, 9000]
BASE_PD = np.array([.055, .065, .095, .14])

# ---------------- loans
b = rng.choice(len(br), N, p=br.w / br.w.sum())
prod = rng.choice(4, N, p=[.31, .27, .28, .14])
seg = np.where(rng.random(N) < .75, np.array([1, 2, 0, 3])[prod], rng.integers(0, 4, N))   # segment follows product mostly
month0 = rng.choice(22, N, p=(1 + .025 * np.arange(22)) / (1 + .025 * np.arange(22)).sum())   # Jan24..Oct25
day = rng.integers(1, 29, N)
disb = (JAN24 + month0).astype("datetime64[D]") + (day - 1)
tenure = np.select([prod == p for p in range(4)], [rng.choice(TEN[p], N) for p in range(4)])
amount = np.maximum(500, np.round(np.exp(rng.normal(np.log(np.array(AMT)[prod]), .35)) / 500) * 500)
rate = 22.0
emi = np.round(amount * (1 + rate / 100 * tenure / 12) / tenure, 2)
total = np.round(emi * tenure, 2)
loans = pd.DataFrame({"loan_id": [f"LN{i:07d}" for i in range(1, N + 1)], "state": br.state.values[b],
                      "branch_code": br.code.values[b], "branch_name": br.name.values[b],
                      "product": np.array(PRODUCTS)[prod], "segment": np.array(SEGMENTS)[seg],
                      "disbursement_date": disb, "disbursed_amount": amount, "tenure_months": tenure,
                      "instalment_amount": emi, "total_payable": total})

# ---------------- borrower behaviour -> one payment per paid instalment
pd_loan = np.clip(BASE_PD[prod] * br.risk.values[b] * np.where(seg == 3, 1.6, 1.0), 0, .5)
k_default = np.where(rng.random(N) < pd_loan, rng.integers(2, 99, N) % np.maximum(tenure - 1, 1) + 2, 10**6)
late_loan = rng.random(N) < np.where(seg == 3, .42, .2)

li = np.repeat(np.arange(N), tenure)
k = np.arange(len(li)) - np.repeat(np.cumsum(tenure) - tenure, tenure) + 1
due_m = month0[li] + k
due = (JAN24 + due_m).astype("datetime64[D]") + (day[li] - 1)
delay = np.where(late_loan[li], rng.integers(3, 41, len(li)), np.where(rng.random(len(li)) < .4, rng.integers(1, 8, len(li)), 0))
cuttack = int(np.where(br.code.values == "OD01")[0][0])
monsoon = (b[li] == cuttack) & (due_m >= 18) & (due_m <= 21) & (rng.random(len(li)) < .38)   # Jul-Oct 2025
delay = np.where(monsoon, rng.integers(35, 101, len(li)), delay)
pay_date = due + delay
ok = (k < k_default[li]) & (pay_date <= CUTOFF)
t_loan, t_date = li[ok], pay_date[ok]

# digital share grows ~15% -> ~55%; the digital mix depends on the product (bigger loans -> bank transfer)
mon = (t_date.astype("datetime64[M]") - JAN24).astype(int).clip(0, 23)
digital = rng.random(len(t_loan)) < np.clip(.15 + .40 * mon / 23 + br.dig.values[b[t_loan]], .03, .95)
u = rng.random(len(t_loan))
bank_p = np.array([.2, .4, .15, .1])[prod[t_loan]]
aeps_p = np.array([.2, .1, .3, .4])[prod[t_loan]]
dig_ch = np.where(u < bank_p, "Bank Transfer", np.where(u < bank_p + aeps_p, "AePS", "UPI"))
channel = np.where(digital, dig_ch, "Cash")
# ticket size differs by channel: AePS / UPI customers more often pay an instalment in two smaller parts
split = rng.random(len(t_loan)) < pd.Series(channel).map({"Cash": .10, "UPI": .22, "AePS": .38, "Bank Transfer": .05}).values
part1 = np.where(split, np.round(emi[t_loan] * .5, 2), emi[t_loan])
part2_date = t_date + rng.integers(1, 11, len(t_loan))
keep2 = split & (part2_date <= CUTOFF)
rep = pd.concat([pd.DataFrame({"loan_idx": t_loan, "repayment_date": t_date, "amount": part1, "channel": channel}),
                 pd.DataFrame({"loan_idx": t_loan[keep2], "repayment_date": part2_date[keep2],
                               "amount": np.round(emi[t_loan[keep2]] - part1[keep2], 2), "channel": channel[keep2]})], ignore_index=True)
rep = rep.sort_values(["repayment_date", "loan_idx"], kind="stable").reset_index(drop=True)
rep["transaction_id"] = [f"TXN{i:09d}" for i in range(1, len(rep) + 1)]
rep["loan_id"] = loans.loan_id.values[rep.loan_idx]
rep["source_system"] = "MIS_" + br.sc.values[b[rep.loan_idx]]
rep["branch_i"] = b[rep.loan_idx]
rep["repayment_date"] = pd.to_datetime(rep.repayment_date)
print(f"clean data: {len(loans):,} loans, {len(rep):,} repayments")

# ---------------- seed 6 problems (answer key saved to data/seeded_bugs_ground_truth.json)
gt = {}
code = br.code.values
# 3. paise: Kanker feed reports 100x amounts from Mar-2025
m = (code[rep.branch_i] == "CG02") & (rep.repayment_date >= "2025-03-01")
rep.loc[m, "amount"] = rep.loc[m, "amount"] * 100
rep.loc[m, "source_system"] = "MIS_CG_V2"
gt["3_paise_units"] = {"what": "Kanker (CG02) source MIS_CG_V2 reports paise from 2025-03-01", "rows": int(m.sum())}
# 2. missing month: Pauri has no uploads for Dec-2025
m = (code[rep.branch_i] == "UK02") & (rep.repayment_date >= "2025-12-01")
gt["2_missing_month"] = {"what": "Pauri (UK02) uploads missing for 2025-12", "rows_removed": int(m.sum())}
rep = rep[~m].copy()
# 5. repayment before disbursement
elig = rep.index[(code[rep.branch_i] != "UK02") & (rep.source_system != "MIS_CG_V2")]
i5 = rng.choice(elig, int(len(rep) * .002), replace=False)
rep.loc[i5, "repayment_date"] = pd.to_datetime(disb[rep.loc[i5, "loan_idx"].values]) - pd.to_timedelta(rng.integers(1, 61, len(i5)), unit="D")
gt["5_date_before_disbursement"] = {"what": "repayment_date earlier than disbursement_date", "rows": len(i5), "ids": rep.loc[i5, "transaction_id"].tolist()}
# 6. negative amounts + overpayments (one payment bigger than the whole loan)
pool = rep.index.difference(i5)
pool = pool[(rep.loc[pool, "source_system"] != "MIS_CG_V2").values]
i6 = rng.choice(pool, int(len(rep) * .001), replace=False)
rep.loc[i6, "amount"] = -rep.loc[i6, "amount"]
pool2 = pool.difference(i6)
i6b = rng.choice(pool2, 300, replace=False)
rep.loc[i6b, "amount"] = np.round(total[rep.loc[i6b, "loan_idx"].values] * 1.2, 2)
gt["6_negative_and_overpaid"] = {"what": "negative amounts, and single payments of 120% of total_payable", "negative_rows": len(i6),
                                 "overpaid_rows": len(i6b), "negative_ids": rep.loc[i6, "transaction_id"].tolist(),
                                 "overpaid_ids": rep.loc[i6b, "transaction_id"].tolist()}
# 4. orphans
n4 = int(len(rep) * .003)
orph = rep.sample(n4, random_state=1).copy()
orph["loan_id"] = [f"LN{x:07d}" for x in rng.integers(9_000_000, 9_999_999, n4)]
orph["transaction_id"] = [f"TXN9{i:08d}" for i in range(1, n4 + 1)]
rep = pd.concat([rep, orph])
gt["4_orphan_loan_ids"] = {"what": "repayments whose loan_id is not in loans", "rows": n4, "ids": orph.transaction_id.tolist()}
# 1. exact duplicates
dup = rep.sample(int(len(rep) * .006), random_state=2)
rep = pd.concat([rep, dup]).sort_values(["repayment_date", "transaction_id"], kind="stable")
gt["1_exact_duplicates"] = {"what": "fully duplicated rows", "rows": len(dup), "ids": dup.transaction_id.tolist()}

rep["repayment_date"] = pd.to_datetime(rep.repayment_date).dt.strftime("%Y-%m-%d")
loans["disbursement_date"] = pd.to_datetime(loans.disbursement_date).dt.strftime("%Y-%m-%d")
rep[["transaction_id", "loan_id", "repayment_date", "amount", "channel", "source_system"]].to_csv("data/repayments.csv", index=False)
loans.to_csv("data/loans.csv", index=False)
json.dump(gt, open("data/seeded_bugs_ground_truth.json", "w"), indent=1)
print(f"written: loans={len(loans):,} repayments={len(rep):,}")
