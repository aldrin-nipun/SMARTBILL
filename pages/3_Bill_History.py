"""
Page 4: Bill History & Analytics
Historical trends, slab analysis, seasonality.
"""
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import numpy as np
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils.fake_data import generate_daily_usage, generate_past_bills
from utils.billing import calculate_tneb_bill, get_slab_breakdown

st.set_page_config(page_title="Bill History · SmartEBill", page_icon="📊", layout="wide")
st.markdown("""
<style>
[data-testid="metric-container"] { background:#1a1f35; border:1px solid #2a3050; border-radius:12px; padding:16px; }
</style>""", unsafe_allow_html=True)

st.markdown("# 📊 Bill History & Analytics")
st.markdown("Analyse your past consumption patterns and billing trends.")

# ── Load data ─────────────────────────────────────────────────────────────────
daily  = generate_daily_usage(365)
bills  = generate_past_bills(8)
bills["month"] = range(len(bills))
# Totals
avg_bill  = bills["bill_inr"].mean()
max_bill  = bills["bill_inr"].max()
min_bill  = bills["bill_inr"].min()
avg_units = bills["units"].mean()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Avg bill (6 cycles)", f"₹{avg_bill:,.0f}")
c2.metric("Highest bill",        f"₹{max_bill:,.0f}")
c3.metric("Lowest bill",         f"₹{min_bill:,.0f}")
c4.metric("Avg units/cycle",     f"{avg_units:.0f} kWh")

st.divider()

# ── Bill trend (full width now) ───────────────────────────────────────────────
st.markdown("#### 📈 Bill trend across cycles")
fig_bt = go.Figure()
fig_bt.add_trace(go.Bar(
    x=bills["cycle"], y=bills["bill_inr"],
    marker_color="#3b82f6",
    text=bills["bill_inr"].apply(lambda v: f"₹{v:,.0f}"),
    textposition="outside",
))
fig_bt.add_trace(go.Scatter(
    x=bills["cycle"], y=bills["bill_inr"],
    mode="lines+markers", name="Trend",
    line=dict(color="#f5a623", width=2),
    marker=dict(size=6),
))
fig_bt.update_layout(
    template="plotly_dark", height=280,
    margin=dict(l=0, r=0, t=8, b=0),
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    showlegend=False, yaxis_title="₹",
    xaxis=dict(tickangle=-30, tickfont_size=10),
)
st.plotly_chart(fig_bt, use_container_width=True)

st.divider()

# ── Monthly avg consumption ───────────────────────────────────────────────────
st.markdown("#### 📆 Monthly average daily consumption")
daily["month"] = daily["date"].dt.month
daily["month_name"] = daily["date"].dt.strftime("%b")
monthly = daily.groupby("month_name", sort=False)["kwh"].mean().reset_index()
month_order = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
monthly["month_name"] = pd.Categorical(monthly["month_name"], categories=month_order, ordered=True)
monthly = monthly.sort_values("month_name")

bar_colors = ["#ef4444" if v > 20 else "#f59e0b" if v > 14 else "#3b82f6"
              for v in monthly["kwh"]]
fig_m = go.Figure(go.Bar(
    x=monthly["month_name"], y=monthly["kwh"],
    marker_color=bar_colors,
    text=monthly["kwh"].round(1),
    textposition="outside",
))
avg_kwh = monthly["kwh"].mean()
fig_m.add_trace(go.Scatter(
    x=monthly["month_name"],
    y=[avg_kwh] * len(monthly),
    mode="lines",
    name="Annual avg",
    line=dict(color="#4ade80", width=1.5, dash="dash"),
    showlegend=True,
))
fig_m.update_layout(
    template="plotly_dark", height=270,
    margin=dict(l=0, r=0, t=8, b=0),
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    yaxis_title="kWh/day",
)
st.plotly_chart(fig_m, use_container_width=True)

st.divider()

# ── Full history table ────────────────────────────────────────────────────────
st.markdown("#### 📋 Full billing history")
st.dataframe(
    bills[["cycle", "units", "bill_inr", "slab"]]
    .rename(columns={"cycle": "Billing Cycle", "units": "Units (kWh)",
                     "bill_inr": "Bill (₹)", "slab": "Slab"})
    .style.format({"Units (kWh)": "{:,}", "Bill (₹)": "₹{:,.0f}"}),
    use_container_width=True, hide_index=True,
)

# ── What-if simulator ─────────────────────────────────────────────────────────
st.divider()
st.markdown("#### 🧮 What-if Bill Simulator")
st.markdown("Slide to see how units map to TNEB bill — understand the slab impact.")
sim_units = st.slider("Units consumed this cycle", 0, 1500, 600, 10)
sim_bill  = calculate_tneb_bill(sim_units)
sc1, sc2, sc3 = st.columns(3)
sc1.metric("Energy charge", f"₹{sim_bill['energy_charge']:,.0f}")
sc2.metric("Fixed charge",  f"₹{sim_bill['fixed_charge']}")
sc3.metric("Total bill",    f"₹{sim_bill['total']:,.0f}", sim_bill["slab"])

# Slab fill chart
all_units = list(range(0, 1501, 10))
all_bills = [calculate_tneb_bill(u)["total"] for u in all_units]
fig_sim = go.Figure()
fig_sim.add_trace(go.Scatter(x=all_units, y=all_bills, mode="lines",
                              line=dict(color="#3b82f6", width=2),
                              fill="tozeroy", fillcolor="rgba(59,130,246,0.1)",
                              name="Bill amount"))
fig_sim.add_vline(x=sim_units, line_dash="dash", line_color="#f5a623",
                  annotation_text=f"₹{sim_bill['total']:,.0f}", annotation_font_color="#f5a623")
# Slab boundaries
for boundary, label in [(200, "Free ends"), (400, "₹1.5→₹3"), (1000, "₹3→₹6.6")]:
    fig_sim.add_vline(x=boundary, line_dash="dot", line_color="#4ade80",
                      annotation_text=label, annotation_font_size=9,
                      annotation_font_color="#4ade80")
fig_sim.update_layout(
    template="plotly_dark", height=260,
    margin=dict(l=0, r=0, t=8, b=0),
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    xaxis_title="Units (kWh)", yaxis_title="Bill (₹)",
)
st.plotly_chart(fig_sim, use_container_width=True)
st.caption("Notice the steep jump after 1000 units — ₹6.6/unit kicks in. Try to stay below 1000 units!")
