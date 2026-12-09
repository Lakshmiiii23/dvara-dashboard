-- KPI tables. They hold sums (additive); ratios are computed as sum/sum at whatever level you filter to.
-- Rows flagged is_data_gap (branch-month with missing uploads) are left out, because their DPD would be wrong.

-- grain: month_end x branch x product
create or replace table marts.kpi_monthly as
select f.month_end, b.state, b.branch_name, p.product,
       sum(principal_outstanding)                                                  as outstanding,
       sum(case when days_past_due > 30 then principal_outstanding else 0 end)     as par30_amt,
       sum(case when days_past_due > 90 then principal_outstanding else 0 end)     as par90_amt,
       sum(case when days_past_due = 0 then principal_outstanding else 0 end)      as dpd_0,
       sum(case when days_past_due between 1 and 30 then principal_outstanding else 0 end)  as dpd_1_30,
       sum(case when days_past_due between 31 and 60 then principal_outstanding else 0 end) as dpd_31_60,
       sum(case when days_past_due between 61 and 90 then principal_outstanding else 0 end) as dpd_61_90,
       sum(case when days_past_due > 90 then principal_outstanding else 0 end)     as dpd_90_plus,
       sum(demand_in_month)                                                        as demand,
       sum(least(paid_in_month, demand_in_month))                                  as regular_collected,
       sum(greatest(paid_in_month - demand_in_month, 0))                           as extra_collected
from marts.fact_loan_monthly f
join marts.dim_branch b using (branch_key) join marts.dim_product p using (product_key)
where not is_data_gap
group by all;

-- grain: cohort_month x months_on_book x state x branch x product. Cumulative principal recovered / principal disbursed.
create or replace table marts.kpi_vintage as
with grid as (select l.loan_id, l.cohort_month, l.state, l.branch_name, l.product, l.disbursed_amount, l.total_payable, g.mob
              from staging.loans l cross join generate_series(0, 23) g(mob)
              where l.cohort_month + to_months(g.mob::int) <= date '2025-12-01'),
paid as (select loan_id, datediff('month', l.cohort_month, date_trunc('month', t.repayment_date)) as mob, sum(amount_inr) as amt
         from staging.repayments t join staging.loans l using (loan_id) group by 1, 2),
j as (select grid.*, sum(coalesce(paid.amt, 0)) over (partition by grid.loan_id order by grid.mob) as paid_cum
      from grid left join paid on paid.loan_id = grid.loan_id and paid.mob = grid.mob)
select cohort_month, mob as months_on_book, state, branch_name, product, count(*) as loans, sum(disbursed_amount) as disbursed,
       sum(disbursed_amount * least(paid_cum, total_payable) / total_payable) as principal_recovered
from j group by all;

-- grain: month x state x branch x product x channel
create or replace table marts.kpi_digital as
select date_trunc('month', t.repayment_date)::date as month_start, b.state, b.branch_name, p.product, t.channel, t.channel_group,
       count(*) as txns, sum(t.amount_inr) as amount
from marts.fact_repayment_txns t join marts.dim_branch b using (branch_key) join marts.dim_product p using (product_key) group by all;

-- one-row summary used by the dashboard's Data quality tab
create or replace table marts.pipeline_stats as
select (select count(*) from raw.repayments) as raw_rows,
       (select count(*) from marts.fact_repayment_txns) as clean_rows,
       (select count(*) from staging.quarantine) as quarantined_rows;
