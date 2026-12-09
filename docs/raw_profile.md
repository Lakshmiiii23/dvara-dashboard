# Raw data profile

Run on the raw tables before any cleaning (`run_pipeline.py`). Left column = what the profiling queries found; right = the answer key.

- raw.loans: 60,000 rows;  raw.repayments: 601,321 rows

| Issue | Found by profiling | Seeded (answer key) |
|---|---|---|
| 1 Exact duplicate rows | 3,586 surplus rows | 3,586 |
| 2 Missing month for a branch | UK02 2025-12 | UK02 2025-12 |
| 3 Unit mismatch (paise) | source MIS_CG_V2: median payment = 100x the instalment | MIS_CG_V2 (Kanker) |
| 4 Orphan loan_ids | 1,787 | 1,787 |
| 5 Repayment before disbursement | 1,191 | 1,191 |
| 6a Negative amounts | 596 | 595 |
| 6b Payment > total payable | 300 | 300 |

Every seeded problem was found by profiling. Counts match the answer key, except 6a is one higher: an orphan row was copied from a negative-amount row, so it carries both problems.