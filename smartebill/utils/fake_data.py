"""
Fake Data Generator for SmartEBill Predictor
All data is simulated – no ESP32 hardware needed.
Generates realistic Chennai household electricity patterns.
"""
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

np.random.seed(42)

# ── Simulated household profile ───────────────────────────────────────────────
HOUSEHOLD = {
    "name": "Jagan's Home",
    "location": "Chennai",
    "connection_type": "LT Domestic",
    "consumer_no": "TN-CH-2024-88421",
    "sanction_load": "3 kW",
}

# Typical Chennai household devices (pre-loaded, no JSON needed)
FAKE_DEVICES = [
    {"name": "AC 1.5 Ton",         "watts": 1500, "category": "Cooling",       "daily_hours": 8.0},
    {"name": "Refrigerator",        "watts": 150,  "category": "Kitchen",       "daily_hours": 24.0},
    {"name": "Ceiling Fan (x3)",    "watts": 225,  "category": "Cooling",       "daily_hours": 12.0},
    {"name": "LED TV 43\"",         "watts": 80,   "category": "Entertainment", "daily_hours": 5.0},
    {"name": "Water Heater (Geyser)","watts": 2000, "category": "Heating",      "daily_hours": 0.5},
    {"name": "Washing Machine",     "watts": 500,  "category": "Appliances",    "daily_hours": 0.5},
    {"name": "Mixer / Grinder",     "watts": 750,  "category": "Kitchen",       "daily_hours": 0.25},
    {"name": "LED Lights (x8)",     "watts": 72,   "category": "Lighting",      "daily_hours": 6.0},
    {"name": "Laptop",              "watts": 65,   "category": "Electronics",   "daily_hours": 8.0},
    {"name": "Water Pump",          "watts": 375,  "category": "Utility",       "daily_hours": 1.0},
]


def generate_daily_usage(days: int = 180, end_date: datetime = None) -> pd.DataFrame:
    """
    Simulate daily kWh consumption for a Chennai household.
    Accounts for: seasons, weekends, festivals, random noise.
    """
    if end_date is None:
        end_date = datetime.today()
    start_date = end_date - timedelta(days=days - 1)
    dates = [start_date + timedelta(days=i) for i in range(days)]

    records = []
    for date in dates:
        month = date.month
        # Seasonal base consumption
        if month in [4, 5, 6]:      # Chennai summer – AC runs heavy
            base = 24.0
        elif month in [11, 12, 1]:  # NE monsoon / mild winter
            base = 11.0
        elif month in [7, 8, 9]:    # SW monsoon – moderate
            base = 15.0
        else:                        # Shoulder months
            base = 17.0

        # Weekend bump
        weekend = 1.15 if date.weekday() >= 5 else 1.0

        # Festival spikes (Diwali Oct/Nov, Pongal Jan, Deepavali)
        festival = 1.0
        if (month == 10 and date.day in range(20, 26)):
            festival = 1.3  # Diwali lights
        if (month == 1 and date.day in range(13, 17)):
            festival = 1.2  # Pongal cooking

        noise = np.random.normal(0, 1.8)
        kwh = max(5.0, base * weekend * festival + noise)
        records.append({"date": date, "kwh": round(kwh, 2)})

    return pd.DataFrame(records)


def get_current_cycle_data(historical_df: pd.DataFrame, days_elapsed: int) -> pd.DataFrame:
    """Return the last `days_elapsed` rows as the current billing cycle."""
    return historical_df.tail(days_elapsed).copy().reset_index(drop=True)


def generate_live_feed(n_samples: int = 60, base_watts: float = 1800.0) -> pd.DataFrame:
    """
    Simulate 60 seconds of ESP32 live power readings.
    Includes appliance on/off events.
    """
    timestamps = [datetime.now() - timedelta(seconds=n_samples - i) for i in range(n_samples)]
    watts = []
    current = base_watts
    for i in range(n_samples):
        # Random appliance switching events
        event = np.random.random()
        if event > 0.97:
            current += np.random.choice([-1500, 1500, -75, 75, -2000, 2000])
        current = max(100, min(6000, current))
        noise = np.random.normal(0, 30)
        watts.append(round(current + noise, 1))

    return pd.DataFrame({"timestamp": timestamps, "watts": watts})


def nilm_disaggregate(total_kwh: float, devices: list = None, cycle_days: int = 60) -> pd.DataFrame:
    """
    Simulated NILM disaggregation.
    Allocates total_kwh to each device proportionally using ML-predicted usage hours.
    """
    from utils.usage_predictor import predict_usage_hours

    if devices is None or len(devices) == 0:
        return pd.DataFrame(columns=["device", "category", "watts", "kwh", "percentage"])

    device_kwh = []
    for d in devices:
        # Use stored ML-predicted hours, or re-predict if missing
        hours = d.get("daily_hours") or predict_usage_hours(d["watts"], d.get("category", "Other"))
        estimated = (d["watts"] / 1000) * hours * cycle_days
        device_kwh.append(estimated)

    total_estimated = sum(device_kwh)
    scale = total_kwh / total_estimated if total_estimated > 0 else 1.0

    rows = []
    for d, kwh in zip(devices, device_kwh):
        actual = kwh * scale
        rows.append({
            "device":      d["name"],
            "category":    d.get("category", "Other"),
            "watts":       d["watts"],
            "daily_hours": d.get("daily_hours", 0),
            "kwh":         round(actual, 1),
            "percentage":  round((actual / total_kwh) * 100, 1),
        })

    if not rows:
        return pd.DataFrame(columns=["device", "category", "watts", "kwh", "percentage"])
    df = pd.DataFrame(rows).sort_values("kwh", ascending=False).reset_index(drop=True)
    return df


def generate_past_bills(n_cycles: int = 6) -> pd.DataFrame:
    """Simulate last N bi-monthly bill records."""
    from utils.billing import calculate_tneb_bill
    records = []
    today = datetime.today()
    for i in range(n_cycles, 0, -1):
        cycle_end = today - timedelta(days=(i - 1) * 60)
        cycle_start = cycle_end - timedelta(days=60)
        month = cycle_start.month
        if month in [4, 5, 6]:
            units = np.random.randint(700, 1100)
        elif month in [11, 12, 1]:
            units = np.random.randint(300, 550)
        else:
            units = np.random.randint(450, 750)
        bill = calculate_tneb_bill(units)
        records.append({
            "cycle": f"{cycle_start.strftime('%b')}–{cycle_end.strftime('%b %Y')}",
            "units": units,
            "bill_inr": bill["total"],
            "slab": bill["slab"],
        })
    return pd.DataFrame(records)


def savings_tips(disagg_df: pd.DataFrame, projected_bill: dict) -> list:
    """Generate actionable savings tips from NILM output."""
    from utils.billing import calculate_tneb_bill
    tips = []
    total_units = projected_bill["units"]
    current_total = projected_bill["total"]

    for _, row in disagg_df.iterrows():
        device = row["device"]
        pct = row["percentage"]
        watts = row["watts"]

        if "AC" in device and pct > 25:
            saved_kwh = (watts / 1000) * 2 * 60
            new_bill = calculate_tneb_bill(max(0, total_units - saved_kwh))["total"]
            tips.append({"icon": "❄️", "device": device,
                         "action": "Reduce by 2 hrs/day → set 24°C instead of 18°C",
                         "save_inr": round(current_total - new_bill)})

        elif "Heater" in device or "Geyser" in device:
            saved_kwh = (watts / 1000) * 0.25 * 60
            new_bill = calculate_tneb_bill(max(0, total_units - saved_kwh))["total"]
            tips.append({"icon": "🚿", "device": device,
                         "action": "Cut by 15 min/day or switch to solar heater",
                         "save_inr": round(current_total - new_bill)})

        elif "Washing" in device:
            tips.append({"icon": "🫧", "device": device,
                         "action": "Run full loads only & use cold water cycle",
                         "save_inr": round(row["kwh"] * 0.15 * projected_bill.get("effective_rate", 3))})

        elif "Fan" in device:
            tips.append({"icon": "🌀", "device": device,
                         "action": "Use BEE 5-star fan – saves ~40% vs standard",
                         "save_inr": round(row["kwh"] * 0.4 * projected_bill.get("effective_rate", 1.5))})

    if current_total > 4000:
        tips.append({"icon": "☀️", "device": "All devices",
                     "action": "Install 1 kW rooftop solar – offsets ~120 units/month",
                     "save_inr": round(current_total * 0.25)})

    return sorted(tips, key=lambda x: x["save_inr"], reverse=True)[:5]
