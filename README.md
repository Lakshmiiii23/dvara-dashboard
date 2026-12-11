# Financial Inclusion Analytics Warehouse (Task 10)

**Live dashboard:** https://dvara-financial-inclusion.streamlit.app/

Invented loan and repayment data for a rural microfinance lender -> DuckDB warehouse (star schema) -> KPIs -> Streamlit dashboard.

## How to run
```
pip install -r requirements.txt   # (requirements-dev.txt adds matplotlib + playwright for the diagram and screenshots)
python generate_data.py      # makes data/loans.csv, data/repayments.csv and the answer key of seeded problems
python run_pipeline.py       # loads into DuckDB, profiles the raw data, runs sql/01..03
python tests.py              # 7 raw tests (must catch the problems) + 31 warehouse tests (must pass)
python hand_check.py         # recomputes PAR30 (Odisha, Oct 2025) from raw CSVs in pandas
python smoke_test_dashboard.py   # opens the dashboard headlessly with different filter combinations
streamlit run dashboard.py   # dashboard (or just run run_all.ps1 / run_all.sh for the first four steps)
```

## Files
| File | What it does |
|---|---|
| `generate_data.py` | Generates 60,000 loans, ~600k repayments (Jan 2024 - Dec 2025) and seeds 6 data problems |
| `run_pipeline.py` | Loads raw data, profiles it (`docs/raw_profile.md`), then runs the SQL below |
| `sql/01_staging.sql` | Cleaning: de-duplicate, paise -> rupees, quarantine bad rows |
| `sql/02_marts.sql` | Star schema: `dim_date`, `dim_branch`, `dim_product`, `dim_borrower_segment`, `fact_repayment_txns`, `fact_loan_monthly` |
| `sql/03_kpis.sql` | KPI tables (PAR, collection efficiency, vintage, digital) |
| `tests.py` | Data-quality tests -> `docs/test_results.md` |
| `hand_check.py` | One KPI rebuilt by hand |
| `dashboard.py` | Dashboard: 4 required views + a Data quality tab; screenshots in `docs/screenshots/` |
| `smoke_test_dashboard.py` | Checks that every tab works under several filter combinations |
| `docs/` | `kpi_definitions.md`, `schema_diagram.png`, `writeup.md`, `raw_profile.md`, `test_results.md` |

Data is invented. Re-running gives identical numbers (fixed random seed).

## Deployed dashboard
`data/dashboard_data.duckdb` (2 MB) is a slim copy of the KPI tables written by `run_pipeline.py`, so the dashboard can run on a small free host without rebuilding the warehouse. If that file is missing, `dashboard.py` rebuilds it on first start.
