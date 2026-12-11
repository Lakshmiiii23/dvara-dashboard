# Test results

## Raw-layer tests (expected to FAIL - they detect the seeded problems)

| test | detects | offending rows | result |
|---|---|---|---|
| raw_repayment_ids_unique | 1 duplicates | 3,586 | CAUGHT |
| raw_no_missing_branch_month | 2 missing month | 1 | CAUGHT |
| raw_unit_consistent | 3 paise | 1 | CAUGHT |
| raw_loan_ids_exist | 4 orphans | 1,807 | CAUGHT |
| raw_no_repayment_before_disbursement | 5 impossible dates | 1,197 | CAUGHT |
| raw_amounts_positive | 6a negatives | 604 | CAUGHT |
| raw_payment_not_above_total_payable | 6b overpayment | 300 | CAUGHT |

## Mart-layer tests (31 tests, must PASS)

| test | offending rows | result |
|---|---|---|
| loans_loan_id_unique | 0 | PASS |
| loans_keys_not_null | 0 | PASS |
| dim_date_key_unique | 0 | PASS |
| dim_branch_key_unique | 0 | PASS |
| dim_product_key_unique | 0 | PASS |
| dim_segment_key_unique | 0 | PASS |
| fact_txn_id_unique | 0 | PASS |
| fact_loan_month_unique | 0 | PASS |
| txn_branch_fk | 0 | PASS |
| txn_product_fk | 0 | PASS |
| txn_segment_fk | 0 | PASS |
| txn_date_fk | 0 | PASS |
| txn_loan_exists | 0 | PASS |
| loanmonth_branch_fk | 0 | PASS |
| loanmonth_product_fk | 0 | PASS |
| loanmonth_segment_fk | 0 | PASS |
| loanmonth_date_fk | 0 | PASS |
| channel_accepted_values | 0 | PASS |
| no_negative_amounts | 0 | PASS |
| no_repayment_before_disbursement | 0 | PASS |
| single_payment_le_total_payable | 0 | PASS |
| dpd_not_negative | 0 | PASS |
| outstanding_not_negative | 0 | PASS |
| cumulative_paid_le_total_payable | 0 | PASS |
| instalments_paid_le_due | 0 | PASS |
| recon_row_count_raw_vs_mart | 0 | PASS |
| recon_amount_raw_vs_mart | 0 | PASS |
| recon_kpi_vs_fact | 0 | PASS |
| par90_le_par30 | 0 | PASS |
| median_ticket_similar_across_sources | 0 | PASS |
| branch_month_continuity (known gap) | 1 | WARN (known gap) |