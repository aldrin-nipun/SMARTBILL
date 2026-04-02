"""
Page 3: NILM Deep Dive
Detailed appliance-level energy disaggregation.
"""
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import numpy as np
import json
from pathlib import Path
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils.fake_data import nilm_disaggregate
from utils.billing import calculate_tneb_bill

DEVICES_FILE = Path(__file__).parent.parent / "data" / "devices.json"

def load_user_devices():
    if DEVICES_FILE.exists():
        data = json.loads(DEVICES_FILE.read_text())
        return data if data else []
    return []

st.set_page_config(page_title="NILM Analysis · SmartEBill", page_icon="🔍", layout="wide")
st.markdown("""
<style>
[data-testid="metric-container"] { background:#1a1f35; border:1px solid #2a3050; border-radius:12px; padding:16px; }
.live-dot { display:inline-block; width:8px; height:8px; background:#4ade80; border-radius:50%;
            margin-right:6px; animation:pulse 1.5s infinite; }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.3} }
</style>""", unsafe_allow_html=True)

st.markdown("# 🔍 NILM Analysis")
st.markdown("**Non-Intrusive Load Monitoring** — See exactly what's consuming your power.")
st.info("📡 **Simulated mode** — Data is generated algorithmically. Connect an ESP32 in V1.1 to get real readings.")

user_devices = load_user_devices()

if not user_devices:
    st.warning("### ⚡ No devices found\n\nYou haven't added any appliances yet. Go to the **Device Inventory** page, add your devices with their wattage ratings, and come back here to see the full NILM breakdown.")
    st.stop()

# ── Controls ──────────────────────────────────────────────────────────────────
col_ctrl1, col_ctrl2 = st.columns(2)
with col_ctrl1:
    total_kwh = st.slider("Cycle total kWh (adjust to simulate)", 200, 1400, 620, 10)
with col_ctrl2:
    cycle_days = st.slider("Cycle days", 30, 60, 60)

disagg = nilm_disaggregate(total_kwh, user_devices, cycle_days)
bill   = calculate_tneb_bill(total_kwh)

# ── Top metrics ───────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total units",    f"{total_kwh} kWh")
c2.metric("Top consumer",   disagg.iloc[0]["device"],   f"{disagg.iloc[0]['percentage']}%")
c3.metric("Devices tracked", len(disagg))
c4.metric("Bill amount",    f"₹{bill['total']:,.0f}",   bill["slab"])

st.divider()

# ── Charts ────────────────────────────────────────────────────────────────────
col_bar, col_pie = st.columns(2)

with col_bar:
    st.markdown("#### kWh per appliance")
    cat_colors = {
        "Cooling": "#3b82f6", "Kitchen": "#f59e0b", "Heating": "#ef4444",
        "Entertainment": "#a78bfa", "Appliances": "#34d399",
        "Utility": "#60a5fa", "Electronics": "#f472b6", "Lighting": "#fbbf24",
    }
    colors = [cat_colors.get(c, "#8892b0") for c in disagg["category"]]
    fig = go.Figure(go.Bar(
        y=disagg["device"], x=disagg["kwh"],
        orientation="h",
        marker_color=colors,
        text=disagg.apply(lambda r: f"{r['kwh']} kWh ({r['percentage']}%)", axis=1),
        textposition="outside",
    ))
    fig.update_layout(
        template="plotly_dark", height=380,
        margin=dict(l=0, r=80, t=8, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis_title="kWh", yaxis=dict(autorange="reversed"),
    )
    st.plotly_chart(fig, use_container_width=True)

with col_pie:
    st.markdown("#### Cost breakdown (₹)")
    disagg["cost_inr"] = disagg["kwh"].apply(lambda k: round(k * bill["effective_rate"], 0))
    fig2 = go.Figure(go.Pie(
        labels=disagg["device"],
        values=disagg["cost_inr"],
        hole=0.42,
        marker_colors=colors,
        textinfo="percent+label",
        hovertemplate="<b>%{label}</b><br>₹%{value}<extra></extra>",
    ))
    fig2.update_layout(
        template="plotly_dark", height=380,
        margin=dict(l=0, r=0, t=8, b=0),
        paper_bgcolor="rgba(0,0,0,0)", showlegend=False,
    )
    st.plotly_chart(fig2, use_container_width=True)

st.divider()

# ── Detailed table ────────────────────────────────────────────────────────────
st.markdown("#### 📋 Full Appliance Report")
report = disagg.copy()
report["cost_inr"]  = (report["kwh"] * bill["effective_rate"]).round(0).astype(int)
report["daily_kwh"] = (report["kwh"] / cycle_days).round(2)
report = report.rename(columns={
    "device": "Appliance", "category": "Category", "watts": "Watts",
    "kwh": "Cycle kWh", "daily_kwh": "kWh/day",
    "percentage": "Share %", "cost_inr": "Est. Cost ₹",
})
st.dataframe(
    report[["Appliance", "Category", "Watts", "Cycle kWh", "kWh/day", "Share %", "Est. Cost ₹"]]
    .style.format({"Cycle kWh": "{:.1f}", "kWh/day": "{:.2f}", "Share %": "{:.1f}", "Est. Cost ₹": "₹{:,}"}),
    use_container_width=True, hide_index=True,
)


