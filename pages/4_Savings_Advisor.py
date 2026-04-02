"""
Page 5: Savings Advisor
Personalised recommendations to cut your TNEB bill.
"""
import streamlit as st
import plotly.graph_objects as go
import pandas as pd
import json
from pathlib import Path
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils.fake_data import nilm_disaggregate, savings_tips
from utils.billing import calculate_tneb_bill

DEVICES_FILE = Path(__file__).parent.parent / "data" / "devices.json"

def load_user_devices():
    if DEVICES_FILE.exists():
        data = json.loads(DEVICES_FILE.read_text())
        return data if data else []
    return []

st.set_page_config(page_title="Savings Advisor · SmartEBill", page_icon="💡", layout="wide")
st.markdown("""
<style>
[data-testid="metric-container"] { background:#1a1f35; border:1px solid #2a3050; border-radius:12px; padding:16px; }
.tip-big { background:#0f2027; border:1px solid #1e3a5f; border-radius:14px; padding:20px 24px; margin:10px 0; }
.tip-title { font-size:1rem; font-weight:700; color:#cdd6f4; }
.tip-action { color:#94a3b8; font-size:0.88rem; margin-top:4px; }
.save-badge { background:#14532d; color:#4ade80; font-weight:700; padding:4px 14px; border-radius:20px; float:right; font-size:0.88rem; }
</style>""", unsafe_allow_html=True)

st.markdown("# 💡 Savings Advisor")
st.markdown("Personalised tips to reduce your TNEB bill — based on your NILM appliance profile.")

user_devices = load_user_devices()

if not user_devices:
    st.warning("### ⚡ No devices found\n\nYou haven't added any appliances yet. Go to the **Device Inventory** page, add your devices, and come back here for personalised savings tips.")
    st.stop()

# ── Use fixed values — no user-adjustable sliders ─────────────────────────────
cycle_days      = 60
days_elapsed    = 10
profile_daily   = 17.0  # Medium profile default (kWh/day)
current_kwh     = profile_daily * days_elapsed  # 170 kWh at day 10

from utils.fake_data import generate_daily_usage
from utils.predictor import predict_cycle_bill
hist_df         = generate_daily_usage(180)
prediction      = predict_cycle_bill(hist_df, current_kwh, days_elapsed, cycle_days)
projected_units = prediction["projected_units"]

bill    = calculate_tneb_bill(projected_units)
disagg  = nilm_disaggregate(projected_units, user_devices, cycle_days)
tips    = savings_tips(disagg, bill)

# ── Hero ───────────────────────────────────────────────────────────────────────
total_saving = sum(t["save_inr"] for t in tips)
c1, c2, c3 = st.columns(3)
c1.metric("Current predicted bill", f"₹{bill['total']:,.0f}", bill["slab"])
c2.metric("Potential savings",       f"₹{total_saving:,.0f}", "if all tips followed")
c3.metric("Bill after savings",      f"₹{max(0, bill['total'] - total_saving):,.0f}", f"-{round(total_saving/bill['total']*100 if bill['total']>0 else 0)}%")

st.divider()

# ── Tips ───────────────────────────────────────────────────────────────────────
st.markdown("### 🎯 Your personalised action plan")
for i, tip in enumerate(tips, 1):
    save_text = f"Save ₹{tip['save_inr']:,}" if tip["save_inr"] > 0 else "Best practice"
    st.markdown(f"""
    <div class="tip-big">
        <span class="save-badge">{save_text}</span>
        <div class="tip-title">{tip['icon']} {i}. {tip['device']}</div>
        <div class="tip-action">{tip['action']}</div>
    </div>
    """, unsafe_allow_html=True)

st.divider()

# ── Before / after comparison ─────────────────────────────────────────────────
st.markdown("### 📊 Before vs After Savings")
savings_scenario = max(0, projected_units - sum(t.get("save_inr", 0) / max(bill["effective_rate"], 0.1) for t in tips))
bill_after = calculate_tneb_bill(savings_scenario)

fig = go.Figure()
fig.add_trace(go.Bar(
    name="Current", x=["Energy charge", "Fixed charge", "Total"],
    y=[bill["energy_charge"], bill["fixed_charge"], bill["total"]],
    marker_color="#ef4444", text=[f"₹{bill['energy_charge']:,.0f}", f"₹{bill['fixed_charge']}", f"₹{bill['total']:,.0f}"],
    textposition="outside",
))
fig.add_trace(go.Bar(
    name="After savings", x=["Energy charge", "Fixed charge", "Total"],
    y=[bill_after["energy_charge"], bill_after["fixed_charge"], bill_after["total"]],
    marker_color="#4ade80", text=[f"₹{bill_after['energy_charge']:,.0f}", f"₹{bill_after['fixed_charge']}", f"₹{bill_after['total']:,.0f}"],
    textposition="outside",
))
fig.update_layout(
    template="plotly_dark", height=300, barmode="group",
    margin=dict(l=0, r=0, t=8, b=0),
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    legend=dict(orientation="h", y=1.1),
)
st.plotly_chart(fig, use_container_width=True)

# ── Solar calculator ───────────────────────────────────────────────────────────
st.divider()
st.markdown("### ☀️ Rooftop Solar Estimator")
solar_kw = st.slider("System size (kW)", 1.0, 5.0, 1.0, 0.5)
solar_monthly_units = solar_kw * 4 * 30  # ~4 peak sun hours in Chennai
solar_saving_units  = min(projected_units / 2, solar_monthly_units * 2)  # bi-monthly
new_units  = max(0, projected_units - solar_saving_units)
new_bill   = calculate_tneb_bill(new_units)
solar_save = bill["total"] - new_bill["total"]

sc1, sc2, sc3, sc4 = st.columns(4)
sc1.metric("System size",          f"{solar_kw} kW")
sc2.metric("Monthly generation",   f"~{solar_monthly_units:.0f} kWh")
sc3.metric("Bill reduction",       f"₹{solar_save:,.0f}",  "per cycle")
sc4.metric("Payback period",       f"~{max(1, round(solar_kw * 60000 / (solar_save * 6)))} yrs",
           f"at ₹{solar_kw*60000:,.0f} install cost")

st.info(f"💡 A {solar_kw} kW system in Chennai generates ~{solar_monthly_units:.0f} units/month. "
        f"This could reduce your bi-monthly bill from **₹{bill['total']:,.0f}** to **₹{new_bill['total']:,.0f}**.")

# ── TNEB Slab boundary reminder ────────────────────────────────────────────────
st.divider()
st.markdown("### 📌 TNEB Slab Boundaries — Stay Below 1000 Units!")
st.markdown("""
| Units consumed | Rate | Fixed charge | Strategy |
|---|---|---|---|
| 0 – 200 | **FREE** | ₹0 | ✅ Ideal — use mindfully |
| 201 – 400 | ₹1.5 / unit | ₹30 | 👍 Very affordable |
| 401 – 1000 | ₹3.0 / unit | ₹150 | ⚠️ Moderate — watch AC |
| **1001+** | **₹6.6 / unit** | ₹500 | 🚨 Expensive — avoid if possible |

> **Pro tip:** Crossing 1000 units costs ₹6.6 for every additional unit. Reducing from 1100 to 1000 saves **₹660 + ₹350 fixed = ₹1,010** instantly!
""")
