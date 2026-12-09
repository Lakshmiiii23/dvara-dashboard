"""Streamlit dashboard on the warehouse marts.   streamlit run dashboard.py"""
import pathlib
import subprocess
import sys

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Financial Inclusion Analytics", layout="wide", page_icon="🌾")

# First run on a fresh machine / cloud host: the warehouse file is not in the repo, so build it (about a minute).
HERE = pathlib.Path(__file__).parent
if not (HERE / "data" / "dashboard_data.duckdb").exists():
    with st.spinner("First run: generating the data and building the warehouse (about a minute)..."):
        (HERE / "data").mkdir(exist_ok=True)
        for script in ["generate_data.py", "run_pipeline.py"]:
            subprocess.run([sys.executable, script], cwd=HERE, check=True)
NAVY, ORANGE, TEAL, GREY = "#1e3a8a", "#ea580c", "#0d9488", "#94a3b8"
CH_COLORS = {"Cash": GREY, "UPI": NAVY, "AePS": TEAL, "Bank Transfer": "#7c3aed"}
st.markdown("""<style>
.block-container{padding-top:1.2rem}
div[data-testid="stMetric"]{background:rgba(120,120,140,.10);border-left:5px solid #1e3a8a;padding:12px 16px;border-radius:8px}
.insight{background:rgba(234,88,12,.09);border-left:5px solid #ea580c;padding:10px 14px;border-radius:6px;margin:6px 0;font-size:0.95rem}
</style>""", unsafe_allow_html=True)


@st.cache_data
def query(sql):
    con = duckdb.connect(str(HERE / "data" / "dashboard_data.duckdb"), read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


def style(fig, h=380):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=50, b=10), plot_bgcolor="rgba(0,0,0,0)", legend_title_text="")
    fig.update_yaxes(gridcolor="rgba(128,128,128,.25)")
    return fig


def pct(x):
    return "n/a" if pd.isna(x) else f"{x:.2%}"


def insight(text):
    st.markdown(f'<div class="insight">💡 {text}</div>', unsafe_allow_html=True)


# ------------------------------------------------------------ sidebar filters
br = query("select distinct state, branch_name from marts.dim_branch order by 1, 2")
prods = query("select product from marts.dim_product order by 1")["product"].tolist()
st.sidebar.header("Filters")
states = st.sidebar.multiselect("State", sorted(br.state.unique()))
branch_pool = br[br.state.isin(states)] if states else br
branches = st.sidebar.multiselect("Branch", sorted(branch_pool.branch_name))
products = st.sidebar.multiselect("Product", prods)
d0, d1 = st.sidebar.slider("Date range", pd.Timestamp("2024-01-01").date(), pd.Timestamp("2025-12-31").date(),
                           (pd.Timestamp("2024-01-01").date(), pd.Timestamp("2025-12-31").date()), format="MMM YYYY")
st.sidebar.caption("Leave a filter empty to include everything. All ratios are sum(numerator) / sum(denominator).")


def where(date_col):
    parts = [f"{date_col} between date '{d0}' and date '{d1}'"]
    for col, vals in [("state", states), ("branch_name", branches), ("product", products)]:
        if vals:
            parts.append(f"{col} in ({','.join(repr(v) for v in vals)})")
    return " and ".join(parts)


st.title("🌾 Financial Inclusion Analytics")
st.caption("Invented rural microfinance portfolio · 5 states · 15 branches · Jan 2024 – Dec 2025 · built on DuckDB star-schema marts")
tabs = st.tabs(["Portfolio health", "Collection efficiency", "Vintage curves", "Digital collections", "Data quality"])

# ------------------------------------------------------------ 1. portfolio health
with tabs[0]:
    d = query(f"""select month_end, sum(outstanding) outstanding, sum(par30_amt)/sum(outstanding) par30, sum(par90_amt)/sum(outstanding) par90,
                  sum(dpd_0) d0, sum(dpd_1_30) d1, sum(dpd_31_60) d2, sum(dpd_61_90) d3, sum(dpd_90_plus) d4
                  from marts.kpi_monthly where {where('month_end')} group by 1 order by 1""")
    if d.empty:
        st.warning("No data for this selection.")
    else:
        last = d.iloc[-1]
        prev = d.iloc[-2] if len(d) > 1 else last
        c = st.columns(3)
        c[0].metric("Active AUM (outstanding principal)", f"₹{last.outstanding / 1e7:,.1f} Cr")
        c[1].metric("PAR30", pct(last.par30), f"{(last.par30 - prev.par30) * 100:+.2f} pp vs prev month", delta_color="inverse")
        c[2].metric("PAR90", pct(last.par90), f"{(last.par90 - prev.par90) * 100:+.2f} pp vs prev month", delta_color="inverse")
        a, b = st.columns([3, 2])
        fig = px.line(d, x="month_end", y=["par30", "par90"], title="PAR30 and PAR90 over time",
                      color_discrete_map={"par30": ORANGE, "par90": NAVY}).update_yaxes(tickformat=".1%", title="% of outstanding principal")
        fig.add_vrect(x0="2025-07-01", x1="2025-10-31", fillcolor=ORANGE, opacity=0.08, line_width=0)
        a.plotly_chart(style(fig), width="stretch")
        a.caption("Shaded: Jul–Oct 2025, the monsoon stress period built into the Cuttack branch.")
        bk = pd.DataFrame({"DPD bucket": ["Current", "1-30", "31-60", "61-90", "90+"], "Outstanding": [last.d0, last.d1, last.d2, last.d3, last.d4]})
        b.plotly_chart(style(px.bar(bk, x="DPD bucket", y="Outstanding", title=f"DPD buckets, {last.month_end:%b %Y}",
                                    color="DPD bucket", color_discrete_sequence=["#16a34a", "#84cc16", "#f59e0b", ORANGE, "#b91c1c"]).update_layout(showlegend=False)), width="stretch")
        s = query(f"select state, sum(par30_amt)/sum(outstanding) par30 from marts.kpi_monthly where {where('month_end')} and month_end = date '{last.month_end:%Y-%m-%d}' group by 1 order by 2")
        if not s.empty:
            worst = s.iloc[-1]
            insight(f"Highest PAR30 in {last.month_end:%b %Y}: <b>{worst.state} at {worst.par30:.1%}</b>, versus {s.par30.min():.1%} in the best state ({s.iloc[0].state}).")
        b2 = query(f"select branch_name, sum(par30_amt)/sum(outstanding) par30 from marts.kpi_monthly where {where('month_end')} and month_end = date '{last.month_end:%Y-%m-%d}' group by 1 order by 2")
        st.plotly_chart(style(px.bar(b2, x="par30", y="branch_name", orientation="h", title=f"PAR30 by branch, {last.month_end:%b %Y}",
                                     color_discrete_sequence=[ORANGE]).update_xaxes(tickformat=".0%"), 460), width="stretch")

# ------------------------------------------------------------ 2. collection efficiency
with tabs[1]:
    ce = query(f"""select state, branch_name, sum(regular_collected)/sum(demand) ce, sum(extra_collected) extra from marts.kpi_monthly
                   where {where('month_end')} group by 1, 2 having sum(demand) > 0 order by ce""")
    if ce.empty:
        st.warning("No data for this selection.")
    else:
        tot = query(f"select sum(regular_collected)/sum(demand) ce, sum(extra_collected) extra from marts.kpi_monthly where {where('month_end')}").iloc[0]
        c = st.columns(3)
        c[0].metric("Collection efficiency", pct(tot.ce))
        c[1].metric("Lowest branch", f"{ce.iloc[0].branch_name} · {ce.iloc[0].ce:.1%}")
        c[2].metric("Extra payments (not counted)", f"₹{tot.extra / 1e5:,.1f} L")
        a, b = st.columns(2)
        a.plotly_chart(style(px.bar(ce, x="ce", y="branch_name", color="state", orientation="h", title="By branch (lowest first)")
                             .update_xaxes(tickformat=".0%", range=[0.5, 1]), 440), width="stretch")
        s = query(f"select state, sum(regular_collected)/sum(demand) ce from marts.kpi_monthly where {where('month_end')} group by 1 order by 2")
        b.plotly_chart(style(px.bar(s, x="ce", y="state", orientation="h", title="By state", color_discrete_sequence=[NAVY])
                             .update_xaxes(tickformat=".0%", range=[0.5, 1]), 440), width="stretch")
        h = query(f"""select branch_name, month_end, sum(regular_collected)/sum(demand) ce from marts.kpi_monthly
                      where {where('month_end')} and month_end >= date '2024-02-01' group by 1, 2 having sum(demand) > 0""")
        st.plotly_chart(style(px.imshow(h.pivot(index="branch_name", columns="month_end", values="ce"), color_continuous_scale="RdYlGn",
                                        zmin=0.6, zmax=1, aspect="auto", title="Branch × month collection efficiency (red = underperforming)"), 460), width="stretch")
        insight(f"Weakest branch over the selected period: <b>{ce.iloc[0].branch_name} ({ce.iloc[0].state}) at {ce.iloc[0].ce:.1%}</b>. "
                "Collection efficiency counts only up to the instalment due; extra payments are shown separately.")

# ------------------------------------------------------------ 3. vintage
with tabs[2]:
    v = query(f"""select strftime(cohort_month, '%Y-%m') cohort, months_on_book, sum(principal_recovered)/sum(disbursed) recovered
                  from marts.kpi_vintage where {where('cohort_month')} group by 1, 2 order by 1, 2""")
    if v.empty:
        st.warning("No data for this selection.")
    else:
        fig = px.line(v, x="months_on_book", y="recovered", color="cohort", title="Cumulative principal recovered by months since disbursement (one line per cohort)",
                      color_discrete_sequence=px.colors.sequential.Viridis).update_yaxes(tickformat=".0%", title="% of principal recovered").update_xaxes(title="Months since disbursement")
        st.plotly_chart(style(fig, 460), width="stretch")
        piv = v[v.months_on_book.isin([3, 6, 9, 12])].pivot(index="cohort", columns="months_on_book", values="recovered")
        st.dataframe(piv.rename(columns=lambda m: f"Month {m}").style.format("{:.1%}", na_rep="–"), width="stretch")
        st.caption("Each line is the group of loans disbursed in one month. A cohort whose line sits lower than the others is repaying slower.")

# ------------------------------------------------------------ 4. digital
with tabs[3]:
    dg = query(f"""select month_start, channel, channel_group, sum(txns) txns, sum(amount) amount from marts.kpi_digital
                   where {where('month_start')} and month_start >= date '2024-02-01' group by 1, 2, 3 order by 1""")
    if dg.empty:
        st.warning("No data for this selection.")
    else:
        m = dg.groupby(["month_start", "channel_group"])[["txns", "amount"]].sum().unstack(fill_value=0)
        for k in [("amount", "Digital"), ("amount", "Cash"), ("txns", "Digital"), ("txns", "Cash")]:
            if k not in m.columns:
                m[k] = 0.0
        s = pd.DataFrame({"share_value": m[("amount", "Digital")] / (m[("amount", "Digital")] + m[("amount", "Cash")]),
                          "share_count": m[("txns", "Digital")] / (m[("txns", "Digital")] + m[("txns", "Cash")]),
                          "digital_amount": m[("amount", "Digital")]})
        s["MoM"], s["YoY"] = s.digital_amount.pct_change(), s.digital_amount.pct_change(12)
        s = s.reset_index()
        c = st.columns(4)
        c[0].metric("Digital share (value)", f"{s.share_value.iloc[-1]:.1%}", f"{(s.share_value.iloc[-1] - s.share_value.iloc[0]) * 100:+.0f} pp since {s.month_start.iloc[0]:%b %Y}")
        c[1].metric("Digital share (count)", f"{s.share_count.iloc[-1]:.1%}")
        c[2].metric("MoM growth (digital ₹)", pct(s.MoM.iloc[-1]) if len(s) > 1 else "n/a")
        c[3].metric("YoY growth (digital ₹)", pct(s.YoY.iloc[-1]) if len(s) > 12 else "n/a")
        a, b = st.columns(2)
        sh = s.rename(columns={"share_value": "By value", "share_count": "By count"})
        a.plotly_chart(style(px.line(sh, x="month_start", y=["By value", "By count"], title="Digital share of collections",
                                     color_discrete_sequence=[NAVY, TEAL]).update_yaxes(tickformat=".0%")), width="stretch")
        mix = dg.groupby(["month_start", "channel"], as_index=False).amount.sum()
        b.plotly_chart(style(px.area(mix, x="month_start", y="amount", color="channel", groupnorm="fraction", title="Channel mix by value",
                                     color_discrete_map=CH_COLORS).update_yaxes(tickformat=".0%")), width="stretch")
        g = s[s.month_start >= "2024-08-01"]
        a, b = st.columns(2)
        a.plotly_chart(style(px.bar(g, x="month_start", y="MoM", title="Digital collections: month-on-month growth",
                                    color_discrete_sequence=[NAVY]).update_yaxes(tickformat=".0%")), width="stretch")
        a.caption("Growth is shown from Aug 2024 (MoM) and Aug 2025 (YoY): the loan book starts at zero in Jan 2024, so earlier growth only reflects the book building up.")
        tk = dg.groupby("channel", as_index=False)[["txns", "amount"]].sum()
        tk["avg_payment"] = tk.amount / tk.txns
        b.plotly_chart(style(px.bar(tk.sort_values("avg_payment"), x="avg_payment", y="channel", orientation="h", color="channel",
                                    color_discrete_map=CH_COLORS, title="Average payment size by channel (₹)", text_auto=",.0f").update_layout(showlegend=False)), width="stretch")
        gy = s.dropna(subset=["YoY"])
        gy = gy[gy.month_start >= "2025-08-01"]
        if not gy.empty:
            st.dataframe(gy[["month_start", "YoY"]].assign(month_start=lambda x: x.month_start.dt.strftime("%b %Y")).rename(columns={"month_start": "Month", "YoY": "YoY growth"})
                         .style.format({"YoY growth": "{:.0%}"}), width="stretch", hide_index=True)
        insight(f"Digital share of collections rose from <b>{s.share_value.iloc[0]:.0%}</b> to <b>{s.share_value.iloc[-1]:.0%}</b> over the period. "
                "Digital payers more often pay in smaller parts, so their average payment is smaller than for cash/bank transfer.")
        if query("select count(*) n from marts.branch_month_coverage where txns = 0").n[0] > 0:
            st.info("Data note: Pauri (UK02) has no repayment uploads for Dec 2025, so that month is slightly understated.")

# ------------------------------------------------------------ 5. data quality
with tabs[4]:
    st.subheader("What the cleaning step found and removed")
    q = query("select reject_reason as reason, count(*) as rows, round(sum(amount_inr),0) as amount_inr from staging.quarantine group by 1 order by 2 desc")
    stats = query("select * from marts.pipeline_stats").iloc[0]
    c = st.columns(3)
    c[0].metric("Raw repayment rows", f"{stats.raw_rows:,}")
    c[1].metric("Quarantined rows", f"{q.rows.sum():,}")
    c[2].metric("Clean payments in warehouse", f"{stats.clean_rows:,}")
    st.dataframe(q, width="stretch", hide_index=True)
    st.markdown("""**Six seeded problems and how each was handled**
1. **Exact duplicate rows** → collapsed with `select distinct`
2. **Missing month for one branch (Pauri, Dec 2025)** → detected, flagged `is_data_gap`, excluded from PAR / collection efficiency
3. **Amounts in paise from one source (Kanker, `MIS_CG_V2`)** → divided by 100
4. **Orphan loan IDs** → quarantined
5. **Repayment before disbursement** → quarantined
6. **Negative amounts / payments above total payable** → quarantined""")
    st.caption("Full profiling and test results are in docs/raw_profile.md and docs/test_results.md.")
