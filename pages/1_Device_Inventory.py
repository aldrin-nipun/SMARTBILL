"""
Page 2: Device Inventory
Manage your household appliance list for NILM disaggregation.
"""
import streamlit as st
import plotly.express as px
import pandas as pd
import json
from pathlib import Path
from datetime import datetime
import sys, os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from utils.fake_data import FAKE_DEVICES
from utils.usage_predictor import predict_usage_hours

DEVICES_FILE = Path(__file__).parent.parent / "data" / "devices.json"
CATEGORIES = ["Cooling", "Kitchen", "Heating", "Appliances", "Entertainment",
               "Utility", "Electronics", "Lighting", "Other"]

st.set_page_config(page_title="Device Inventory · SmartEBill", page_icon="🔌", layout="wide")
st.markdown("""
<style>
[data-testid="metric-container"] { background:#1a1f35; border:1px solid #2a3050; border-radius:12px; padding:16px 20px; }
.device-card { background:#111827; border:1px solid #1e2740; border-radius:10px; padding:14px 18px; margin:6px 0; }
</style>""", unsafe_allow_html=True)


def load_devices():
    DEVICES_FILE.parent.mkdir(exist_ok=True)
    if DEVICES_FILE.exists():
        return json.loads(DEVICES_FILE.read_text())
    # Start with empty inventory — user must add their own devices
    return []


def save_devices(devices):
    DEVICES_FILE.parent.mkdir(exist_ok=True)
    DEVICES_FILE.write_text(json.dumps(devices, indent=2))


st.markdown("# 🔌 Device Inventory")
st.markdown("Add your household appliances. This powers the **NILM disaggregation** engine.")

devices = load_devices()

# ── Metrics ──────────────────────────────────────────────────────────────────
total_watts = sum(d["watts"] for d in devices)
c1, c2, c3 = st.columns(3)
c1.metric("Total devices", len(devices))
c2.metric("Total rated load", f"{total_watts:,} W  ({total_watts/1000:.1f} kW)")
c3.metric("Sanction load status",
          "⚠️ High load" if total_watts > 5000 else "✅ Normal",
          f"TNEB limit ~3–5 kW for domestic")

if total_watts > 10000:
    st.error("⚠️ Total rated load exceeds 10 kW — this may violate domestic connection limits!")

st.divider()
col_list, col_add = st.columns([2, 1])

# ── Device list ───────────────────────────────────────────────────────────────
with col_list:
    st.markdown("### 📋 Your Appliances")
    if not devices:
        st.info("👈 No devices added yet. Use the form on the right to add your appliances — the NILM breakdown will appear here once you do.")
    else:
        df = pd.DataFrame(devices)
        df["kwh/day"] = (df["watts"] * df.get("daily_hours", 2)) / 1000 if "daily_hours" in df.columns else df["watts"] / 1000
        df["kwh/day"] = df.apply(lambda r: round((r["watts"] * r.get("daily_hours", 2)) / 1000, 2), axis=1)
        df["Monthly kWh"] = (df["kwh/day"] * 30).round(1)

        st.dataframe(
            df[["name", "category", "watts", "kwh/day", "Monthly kWh"]].rename(columns={
                "name": "Device", "category": "Category",
                "watts": "Rated Watts", "kwh/day": "kWh/day",
            }),
            use_container_width=True, hide_index=True,
        )

        # Delete
        del_idx = st.selectbox("Remove device", options=range(len(devices)),
                               format_func=lambda i: devices[i]["name"])
        if st.button("🗑 Remove selected device", type="secondary"):
            devices.pop(del_idx)
            save_devices(devices)
            st.success("Device removed.")
            st.rerun()

    # Category breakdown chart
    if devices:
        st.markdown("#### Load by category")
        cat_df = pd.DataFrame(devices).groupby("category")["watts"].sum().reset_index()
        fig = px.pie(cat_df, names="category", values="watts",
                     hole=0.4, color_discrete_sequence=px.colors.qualitative.Pastel)
        fig.update_layout(template="plotly_dark", height=250,
                          margin=dict(l=0, r=0, t=8, b=0),
                          paper_bgcolor="rgba(0,0,0,0)", showlegend=True)
        st.plotly_chart(fig, use_container_width=True)

# ── Add device form ───────────────────────────────────────────────────────────
with col_add:
    st.markdown("### ➕ Add Appliance")
    st.caption("Daily usage hours are **predicted automatically** by our ML model based on the device type and wattage.")

    # Quick-pick autofill OUTSIDE the form so it updates inputs immediately
    quick = st.selectbox("Quick-fill from common devices",
                         ["— type manually below —"] + [d["name"] for d in FAKE_DEVICES])

    # Resolve defaults from quick-pick
    if quick != "— type manually below —":
        match = next((d for d in FAKE_DEVICES if d["name"] == quick), None)
        default_name  = match["name"]
        default_watts = int(match["watts"])
        default_cat   = match["category"]
    else:
        default_name  = ""
        default_watts = 100
        default_cat   = "Other"

    # Live preview of predicted hours BEFORE form submit
    preview_hours = predict_usage_hours(default_watts, default_cat)
    st.info(f"🤖 **ML predicted usage:** `{preview_hours} hrs/day` for a {default_watts}W {default_cat} device in month {datetime.now().month}")

    with st.form("add_device", clear_on_submit=True):
        name  = st.text_input("Device name *", value=default_name,
                              placeholder="e.g. AC Bedroom")
        watts = st.number_input("Rated watts *", min_value=1, max_value=10000,
                                value=default_watts, step=10,
                                help="Check the sticker/label on your appliance")
        cat   = st.selectbox("Category", CATEGORIES,
                             index=CATEGORIES.index(default_cat) if default_cat in CATEGORIES else 0)
        st.caption("⚡ Daily hours will be auto-predicted by XGBoost when you click Add.")
        submitted = st.form_submit_button("➕ Add device", type="primary", use_container_width=True)

        if submitted:
            if name.strip():
                # Predict hours using XGBoost at submit time
                predicted_hours = predict_usage_hours(int(watts), cat)
                devices.append({
                    "name":        name.strip(),
                    "watts":       int(watts),
                    "category":    cat,
                    "daily_hours": predicted_hours,
                })
                save_devices(devices)
                st.success(f"✅ **{name.strip()}** added — ML predicted **{predicted_hours} hrs/day**")
                st.rerun()
            else:
                st.error("⚠️ Device name is required.")

    st.divider()
    st.markdown("##### 💾 Export")
    st.download_button(
        "Download devices.json",
        data=json.dumps(devices, indent=2),
        file_name="devices.json",
        mime="application/json",
        use_container_width=True,
    )
