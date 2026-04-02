"""
SmartEBill Predictor — Main Dashboard
Run with: streamlit run app.py
"""
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys, os

sys.path.insert(0, os.path.dirname(__file__))

from utils.billing import calculate_tneb_bill, get_slab_breakdown
from utils.fake_data import (
    HOUSEHOLD, FAKE_DEVICES,
    generate_daily_usage, get_current_cycle_data,
    generate_live_feed, nilm_disaggregate,
    generate_past_bills, savings_tips,
)
from utils.predictor import predict_cycle_bill
from utils.notifications import check_notifications
import json
from pathlib import Path

DEVICES_FILE = Path(__file__).parent / "data" / "devices.json"

def load_user_devices():
    if DEVICES_FILE.exists():
        return json.loads(DEVICES_FILE.read_text())
    return []

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="SmartEBill Predictor",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
[data-testid="metric-container"] {
    background: #1a1f35;
    border: 1px solid #2a3050;
    border-radius: 12px;
    padding: 16px 20px;
}
.bill-hero {
    background: linear-gradient(135deg, #1a1f35 0%, #0d1a2e 100%);
    border: 1px solid #2a3050;
    border-radius: 16px;
    padding: 28px;
    margin-bottom: 8px;
    text-align: center;
}
.bill-amount { font-size: 3rem; font-weight: 800; color: #f5a623; line-height: 1; }
.bill-label  { color: #8892b0; font-size: 0.85rem; margin-top: 6px; }
.slab-chip {
    display: inline-block; padding: 3px 12px;
    border-radius: 20px; font-size: 0.78rem; font-weight: 600;
    background: #1e3a1e; color: #4ade80; margin-top: 10px;
}
.tip-card {
    background: #111827;
    border-left: 3px solid #3b82f6;
    border-radius: 8px;
    padding: 12px 16px;
    margin: 6px 0;
    font-size: 0.9rem;
}
.tip-save { color: #4ade80; font-weight: 700; float: right; }
.device-row { padding: 6px 0; border-bottom: 1px solid #1e2740; font-size: 0.9rem; }
.section-hdr { font-size: 1rem; font-weight: 700; color: #cdd6f4; margin: 0 0 12px; }
.live-dot { display:inline-block; width:8px; height:8px; background:#4ade80;
            border-radius:50%; margin-right:6px; animation: pulse 1.5s infinite; }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.3} }
</style>
""", unsafe_allow_html=True)

# ── Session state defaults ────────────────────────────────────────────────────
if "profile" not in st.session_state:
    st.session_state.profile = "Medium (AC + Fridge + Fan)"

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚡ SmartEBill")
    st.markdown(f"*{HOUSEHOLD['name']} · {HOUSEHOLD['location']}*")
    st.caption(f"Consumer: `{HOUSEHOLD['consumer_no']}`")
    st.divider()

    st.markdown("### 📅 Billing Cycle")
    days_elapsed = 10  # Fixed to day 10 of the cycle
    cycle_days = 60
    days_left = cycle_days - days_elapsed
    st.info(f"📆 Day **{days_elapsed}** of {cycle_days} (current cycle)")
    st.progress(days_elapsed / cycle_days, text=f"Day {days_elapsed} / {cycle_days}")

    st.markdown("### 🏠 Household Profile")
    profile = st.selectbox("Simulate usage pattern", [
        "Low (Fan + Fridge only)",
        "Medium (AC + Fridge + Fan)",
        "High (2 AC + Geyser + all)",
    ], index=2)   # Default to High so notification fires immediately
    st.session_state.profile = profile

    # Derive current_kwh from profile + fixed 10 days
    # High profile = 28 kWh/day → 280 kWh at day 10 → projects to 1680 units (well into ₹6.6 slab)
    profile_daily = {"Low": 8.5, "Medium": 17.0, "High": 28.0}
    key = profile.split()[0]
    daily_kwh = profile_daily[key]
    current_kwh = round(daily_kwh * days_elapsed, 1)

    st.markdown(f"**Units so far:** `{current_kwh} kWh`")

    st.divider()
    st.caption("🔌 ESP32 feed: **Simulated**")
    st.caption("📊 NILM: **Fake data mode**")
    st.caption("v1.0 · VIT Chennai · 2026")

# ── Load data ─────────────────────────────────────────────────────────────────
hist_df    = generate_daily_usage(180)
cycle_df   = get_current_cycle_data(hist_df, days_elapsed)
past_bills = generate_past_bills(6)
user_devices = load_user_devices()
prediction = predict_cycle_bill(hist_df, current_kwh, days_elapsed, cycle_days)
proj_units = prediction["projected_units"]
proj_bill  = calculate_tneb_bill(proj_units)
curr_bill  = calculate_tneb_bill(current_kwh)
disagg_df  = nilm_disaggregate(proj_units, user_devices, cycle_days) if user_devices else None
tips       = savings_tips(disagg_df, proj_bill) if disagg_df is not None and not disagg_df.empty else []

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("# ⚡ SmartEBill Predictor")
st.markdown("**Know your TNEB bill 30 days early · Chennai Household Dashboard**")

# ── NOTIFICATIONS (fire immediately on load) ──────────────────────────────────
notifications = check_notifications(current_kwh, proj_units, days_elapsed, cycle_days)
for notif in notifications:
    if notif["severity"] == "critical":
        st.error(f"{notif['icon']} **{notif['title']}**\n\n{notif['message']}")
    elif notif["severity"] == "warning":
        st.warning(f"{notif['icon']} **{notif['title']}**\n\n{notif['message']}")
    else:
        st.info(f"{notif['icon']} **{notif['title']}**\n\n{notif['message']}")

# ── TOP METRICS ───────────────────────────────────────────────────────────────
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("🔮 Predicted Bill",    f"₹{proj_bill['total']:,.0f}",    f"±12% accuracy",        delta_color="off")
c2.metric("⚡ Units So Far",       f"{current_kwh} kWh",             f"+{prediction['daily_rate']} kWh/day")
c3.metric("📦 Projected Units",   f"{proj_units} kWh",              f"{days_left} days left", delta_color="off")
c4.metric("💸 Energy Charge",     f"₹{proj_bill['energy_charge']:,.0f}", proj_bill['slab'],   delta_color="off")
c5.metric("🏷 Fixed Charge",      f"₹{proj_bill['fixed_charge']}",  "per cycle",              delta_color="off")

st.divider()

# ── ROW 1: Bill hero + trend chart ───────────────────────────────────────────
col_hero, col_trend = st.columns([1, 2.5])

with col_hero:
    st.markdown(f"""
    <div class="bill-hero">
        <div class="bill-label">PREDICTED BILL (Cycle End)</div>
        <div class="bill-amount">₹{proj_bill['total']:,.0f}</div>
        <div class="bill-label">
            Range: ₹{calculate_tneb_bill(prediction['units_lower'])['total']:,.0f}
            – ₹{calculate_tneb_bill(prediction['units_upper'])['total']:,.0f}
        </div>
        <div class="slab-chip">{proj_bill['slab']}</div>
        <hr style="border-color:#2a3050;margin:16px 0 10px">
        <div style="display:flex;justify-content:space-between;font-size:0.82rem;color:#8892b0">
            <span>Effective rate</span>
            <span style="color:#f5a623">₹{proj_bill['effective_rate']}/unit</span>
        </div>
        <div style="display:flex;justify-content:space-between;font-size:0.82rem;color:#8892b0;margin-top:6px">
            <span>Due in ~</span>
            <span style="color:#60a5fa">{days_left} days</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

with col_trend:
    st.markdown("##### 📈 Daily Usage Trend (180 days) + Forecast")
    recent = hist_df.copy()
    today = datetime.today()
    today_str = today.strftime("%Y-%m-%d")

    # Convert ALL dates to strings — fixes Plotly int+str TypeError on Python 3.11
    recent["date_str"]   = recent["date"].dt.strftime("%Y-%m-%d")
    cycle_df["date_str"] = cycle_df["date"].dt.strftime("%Y-%m-%d")
    fore_dates = [(today + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(1, days_left + 1)]
    fore_kwh   = [prediction["daily_rate"] + np.random.normal(0, 0.8) for _ in fore_dates]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=recent["date_str"], y=recent["kwh"], name="Historical",
        mode="lines", line=dict(color="#3b82f6", width=1.5),
        fill="tozeroy", fillcolor="rgba(59,130,246,0.08)",
    ))
    fig.add_trace(go.Scatter(
        x=cycle_df["date_str"], y=cycle_df["kwh"], name="This cycle",
        mode="lines", line=dict(color="#a78bfa", width=2.5),
        fill="tozeroy", fillcolor="rgba(167,139,250,0.12)",
    ))
    fig.add_trace(go.Scatter(
        x=fore_dates, y=fore_kwh, name="Forecast",
        mode="lines", line=dict(color="#f5a623", width=2, dash="dash"),
        fill="tozeroy", fillcolor="rgba(245,166,35,0.07)",
    ))
    fig.add_trace(go.Scatter(
        x=[today_str, today_str],
        y=[0, recent["kwh"].max() * 1.1],
        mode="lines+text",
        name="Today",
        line=dict(color="#4ade80", width=1.5, dash="dot"),
        text=["", "Today"],
        textposition="top center",
        textfont=dict(color="#4ade80", size=11),
        showlegend=False,
    ))
    fig.update_layout(
        template="plotly_dark", height=260,
        margin=dict(l=0, r=0, t=8, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=1.08, font_size=11),
        yaxis_title="kWh/day", xaxis_title=None,
    )
    st.plotly_chart(fig, use_container_width=True)

st.divider()

# ── ROW 2: Slab bar + NILM pie + live feed ───────────────────────────────────
col_slab, col_nilm, col_live = st.columns([1.2, 1.3, 1.2])

with col_slab:
    st.markdown("##### 💰 TNEB Slab Breakdown")
    slabs = get_slab_breakdown(proj_units)
    if slabs:
        sdf = pd.DataFrame(slabs)
        colors = ["#4ade80", "#3b82f6", "#f59e0b", "#ef4444"]
        fig_s = go.Figure(go.Bar(
            x=sdf["slab"], y=sdf["charge"],
            marker_color=colors[:len(sdf)],
            text=sdf["charge"].apply(lambda v: f"₹{v:,.0f}"),
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>%{customdata} units × rate<extra></extra>",
            customdata=sdf["units"],
        ))
        fig_s.update_layout(
            template="plotly_dark", height=230,
            margin=dict(l=0, r=0, t=8, b=0),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            showlegend=False, yaxis_title="₹",
        )
        st.plotly_chart(fig_s, use_container_width=True)
        for row in slabs:
            st.caption(f"**{row['slab']}**: {row['units']} units × ₹{row['rate']} = ₹{row['charge']:.0f}")

with col_nilm:
    st.markdown("##### 🔍 NILM Appliance Breakdown")
    cat_colors = {
        "Cooling": "#3b82f6", "Kitchen": "#f59e0b", "Heating": "#ef4444",
        "Entertainment": "#a78bfa", "Appliances": "#34d399",
        "Utility": "#60a5fa", "Electronics": "#f472b6", "Lighting": "#fbbf24",
    }
    if disagg_df is None or disagg_df.empty:
        st.warning("⚡ No devices added yet.\n\nGo to **Device Inventory** page, add your appliances, and the NILM breakdown will appear here automatically.")
    else:
        pie_colors = [cat_colors.get(c, "#8892b0") for c in disagg_df["category"]]
        fig_p = go.Figure(go.Pie(
            labels=disagg_df["device"],
            values=disagg_df["kwh"],
            hole=0.45,
            marker_colors=pie_colors,
            textinfo="percent",
            hovertemplate="<b>%{label}</b><br>%{value} kWh (%{percent})<extra></extra>",
        ))
        fig_p.update_layout(
            template="plotly_dark", height=230,
            margin=dict(l=0, r=60, t=8, b=0),
            paper_bgcolor="rgba(0,0,0,0)",
            showlegend=False,
        )
        st.plotly_chart(fig_p, use_container_width=True)
        top3 = disagg_df.head(3)
        for _, r in top3.iterrows():
            st.caption(f"**{r['device']}**: {r['kwh']} kWh ({r['percentage']}%)")

with col_live:
    st.markdown("##### <span class='live-dot'></span>Live Power Feed (Simulated)", unsafe_allow_html=True)
    live_df = generate_live_feed(60)
    fig_l = go.Figure(go.Scatter(
        x=live_df["timestamp"], y=live_df["watts"],
        mode="lines", fill="tozeroy",
        line=dict(color="#4ade80", width=1.5),
        fillcolor="rgba(74,222,128,0.08)",
    ))
    fig_l.update_layout(
        template="plotly_dark", height=180,
        margin=dict(l=0, r=0, t=8, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="Watts", xaxis_title=None,
        xaxis=dict(showticklabels=False),
    )
    st.plotly_chart(fig_l, use_container_width=True)
    current_w = live_df["watts"].iloc[-1]
    st.metric("Current draw", f"{current_w:.0f} W", f"{current_w/1000:.2f} kW")
    # NILM match
    if disagg_df is not None and not disagg_df.empty:
        closest = disagg_df[abs(disagg_df["watts"] - current_w) < 300]
        if not closest.empty:
            st.success(f"🔍 NILM match: **{closest.iloc[0]['device']}**")
        else:
            st.info("🔍 NILM: Multiple devices on")
    else:
        st.info("🔍 Add devices to enable NILM matching")

st.divider()

# ── ROW 3: Savings tips + Past bills ─────────────────────────────────────────
col_tips, col_hist = st.columns([1.3, 1])

with col_tips:
    st.markdown("##### 💡 Smart Savings Recommendations")
    if not tips:
        st.warning("Add your devices in the **Device Inventory** page to get personalised savings tips.")
    else:
        total_possible = sum(t["save_inr"] for t in tips)
        st.info(f"💰 Following these tips could save you **₹{total_possible:,.0f}** this cycle!")
        for tip in tips:
            save_str = f"Save ₹{tip['save_inr']:,.0f}" if tip["save_inr"] > 0 else "Best practice"
            st.markdown(f"""
            <div class="tip-card">
                {tip['icon']} <strong>{tip['device']}</strong>
                <span class="tip-save">{save_str}</span><br>
                <span style="color:#94a3b8">{tip['action']}</span>
            </div>
            """, unsafe_allow_html=True)

with col_hist:
    st.markdown("##### 📋 Past 6 Billing Cycles")
    fig_h = go.Figure(go.Bar(
        x=past_bills["cycle"],
        y=past_bills["bill_inr"],
        marker_color="#3b82f6",
        text=past_bills["bill_inr"].apply(lambda v: f"₹{v:,.0f}"),
        textposition="outside",
    ))
    # Highlight current predicted — use scatter to avoid Plotly 3.11 annotation bug
    fig_h.add_trace(go.Scatter(
        x=past_bills["cycle"],
        y=[proj_bill["total"]] * len(past_bills),
        mode="lines",
        name=f"Predicted ₹{proj_bill['total']:,.0f}",
        line=dict(color="#f5a623", width=2, dash="dash"),
        showlegend=True,
    ))
    fig_h.update_layout(
        template="plotly_dark", height=260,
        margin=dict(l=0, r=0, t=8, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False, yaxis_title="₹", xaxis_title=None,
        xaxis=dict(tickangle=-30, tickfont_size=10),
    )
    st.plotly_chart(fig_h, use_container_width=True)

    # Summary table
    st.dataframe(
        past_bills.style.format({"bill_inr": "₹{:,.0f}", "units": "{:,}"}),
        use_container_width=True, hide_index=True,
    )
