-- STAGING: clean the raw tables. Nothing is deleted silently - bad rows go to staging.quarantine with a reason.
create schema if not exists staging;

create or replace table staging.loans as
select loan_id, state, branch_code, branch_name, product, segment,
       cast(disbursement_date as date) as disbursement_date,
       date_trunc('month', cast(disbursement_date as date))::date as cohort_month,
       disbursed_amount, tenure_months, instalment_amount, total_payable
from raw.loans;

create or replace table staging.repayments_flagged as
with dedup as (select distinct * from raw.repayments),            -- problem 1: exact duplicates
fixed as (
    select *,
           -- problem 3: the MIS_CG_V2 feed sends paise, convert to rupees
           case when source_system = 'MIS_CG_V2' then amount / 100.0 else amount end as amount_inr
    from dedup)
select f.transaction_id, f.loan_id, cast(f.repayment_date as date) as repayment_date, f.amount_inr, f.channel, f.source_system,
       case when l.loan_id is null                              then 'ORPHAN_LOAN_ID'            -- problem 4
            when f.amount_inr <= 0                              then 'NON_POSITIVE_AMOUNT'       -- problem 6
            when cast(f.repayment_date as date) < l.disbursement_date then 'DATE_BEFORE_DISBURSEMENT' -- problem 5
            when f.amount_inr > l.total_payable + 0.005         then 'EXCEEDS_TOTAL_PAYABLE'     -- problem 6
       end as reject_reason
from fixed f left join staging.loans l using (loan_id);

create or replace table staging.repayments as
select * exclude (reject_reason) from staging.repayments_flagged where reject_reason is null;

create or replace table staging.quarantine as
select * from staging.repayments_flagged where reject_reason is not null;
