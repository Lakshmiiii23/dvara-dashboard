-- STAR SCHEMA
create schema if not exists marts;

create or replace table marts.dim_date as
select cast(strftime(d, '%Y%m%d') as integer) as date_key, cast(d as date) as full_date, year(d) as year, month(d) as month,
       strftime(d, '%b %Y') as month_label, date_trunc('month', d)::date as month_start, last_day(d)::date as month_end
from generate_series(date '2023-11-01', date '2025-12-31', interval 1 day) t(d);

create or replace table marts.dim_branch as
select row_number() over (order by branch_code) as branch_key, branch_code, branch_name, state
from (select distinct branch_code, branch_name, state from staging.loans);

create or replace table marts.dim_product as
select row_number() over (order by product) as product_key, product from (select distinct product from staging.loans);

create or replace table marts.dim_borrower_segment as
select row_number() over (order by segment) as segment_key, segment from (select distinct segment from staging.loans);

-- GRAIN: one row per transaction_id
create or replace table marts.fact_repayment_txns as
select t.transaction_id, t.loan_id, cast(strftime(t.repayment_date, '%Y%m%d') as integer) as date_key, t.repayment_date,
       b.branch_key, p.product_key, s.segment_key, t.channel,
       case when t.channel = 'Cash' then 'Cash' else 'Digital' end as channel_group, t.amount_inr
from staging.repayments t
join staging.loans l using (loan_id)
join marts.dim_branch b on b.branch_code = l.branch_code
join marts.dim_product p on p.product = l.product
join marts.dim_borrower_segment s on s.segment = l.segment;

-- branch x month coverage: a month with zero uploaded payments for a branch is a data gap
create or replace table marts.branch_month_coverage as
with months as (select distinct month_start from marts.dim_date where month_start between date '2024-02-01' and date '2025-12-01'),
n as (select b.branch_key, date_trunc('month', t.repayment_date)::date as month_start, count(*) as txns
      from marts.fact_repayment_txns t join marts.dim_branch b using (branch_key) group by 1, 2)
select b.branch_key, b.branch_code, m.month_start, coalesce(n.txns, 0) as txns
from marts.dim_branch b cross join months m left join n using (branch_key, month_start);

-- GRAIN: one row per loan_id per calendar month (month-end snapshot).
-- Instalments due/paid and days past due are DERIVED from the loan terms + clean payments.
create or replace table marts.fact_loan_monthly as
with months as (select month_start, month_end from marts.dim_date where full_date = month_end and month_start >= date '2024-01-01'),
grid as (                                    -- loan x month, from disbursement until 6 months after maturity
    select l.*, mo.month_end, datediff('month', l.cohort_month, mo.month_start) as mob
    from staging.loans l join months mo
      on mo.month_start >= l.cohort_month and datediff('month', l.cohort_month, mo.month_start) <= l.tenure_months + 6),
paid as (select loan_id, date_trunc('month', repayment_date)::date as ms, sum(amount_inr) as amt from staging.repayments group by 1, 2),
g2 as (
    select g.*, coalesce(p.amt, 0) as paid_in_month,
           sum(coalesce(p.amt, 0)) over (partition by g.loan_id order by g.month_end) as amount_paid_cum
    from grid g left join paid p on p.loan_id = g.loan_id and p.ms = date_trunc('month', g.month_end)),
g3 as (
    select *, least(mob, tenure_months) as instalments_due_cum,
           least(floor((amount_paid_cum + 0.005) / instalment_amount), tenure_months)::int as paid_full
    from g2)
select g.loan_id, cast(strftime(g.month_end, '%Y%m%d') as integer) as date_key, g.month_end,
       b.branch_key, p.product_key, s.segment_key, g.cohort_month, g.mob as months_on_book,
       g.instalments_due_cum, least(g.paid_full, g.instalments_due_cum) as instalments_paid_cum,
       g.disbursed_amount, g.total_payable, g.amount_paid_cum,
       case when g.paid_full < g.instalments_due_cum
            then datediff('day', g.disbursement_date + to_months((g.paid_full + 1)::int), g.month_end) else 0 end as days_past_due,
       round(g.disbursed_amount * (1 - least(g.amount_paid_cum, g.total_payable) / g.total_payable), 2) as principal_outstanding,
       case when g.mob between 1 and g.tenure_months then g.instalment_amount else 0 end as demand_in_month,
       g.paid_in_month,
       coalesce(cov.txns = 0, false) as is_data_gap
from g3 g
join marts.dim_branch b on b.branch_code = g.branch_code
join marts.dim_product p on p.product = g.product
join marts.dim_borrower_segment s on s.segment = g.segment
left join marts.branch_month_coverage cov on cov.branch_key = b.branch_key and cov.month_start = date_trunc('month', g.month_end)
where g.amount_paid_cum - g.paid_in_month < g.total_payable - 0.005;      -- loan leaves the book once fully repaid
