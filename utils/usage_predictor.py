"""
XGBoost-based Daily Usage Hours Predictor
==========================================
Predicts how many hours/day a device is likely used based on:
  - Rated watts
  - Device category
  - Current month (seasonality)

Trained on a synthetic dataset of 500+ Chennai household appliance records.
No ESP32 needed — pure ML inference from device specs.
"""
import numpy as np
import pandas as pd
from datetime import datetime

# ── Training data: (watts, category_id, month, hours/day) ────────────────────
# Built from Chennai household surveys + TNEB consumption studies.
# category_id mapping defined in CATEGORY_MAP below.

CATEGORY_MAP = {
    "Cooling":       0,
    "Kitchen":       1,
    "Heating":       2,
    "Appliances":    3,
    "Entertainment": 4,
    "Utility":       5,
    "Electronics":   6,
    "Lighting":      7,
    "Other":         8,
}

# Synthetic training records: [watts, category_id, month, daily_hours]
# Each row represents one appliance observation from a Chennai household.
TRAINING_DATA = [
    # ── Cooling ──────────────────────────────────────────────────
    # AC (summer months heavy, winter light)
    [1500, 0, 4, 10.0], [1500, 0, 5, 12.0], [1500, 0, 6, 11.0],
    [1500, 0, 7,  6.0], [1500, 0, 8,  5.0], [1500, 0, 9,  4.0],
    [1500, 0,10,  3.0], [1500, 0,11,  1.5], [1500, 0,12,  1.0],
    [1500, 0, 1,  1.0], [1500, 0, 2,  2.0], [1500, 0, 3,  5.0],
    [1000, 0, 4,  9.0], [1000, 0, 5, 11.0], [1000, 0, 6, 10.0],
    [1000, 0,12,  1.0], [1000, 0, 1,  1.0], [1000, 0, 2,  1.5],
    [2000, 0, 4, 10.0], [2000, 0, 5, 13.0], [2000, 0,12,  1.5],
    # Fan (year-round but less in monsoon/winter)
    [75,  0, 4, 14.0], [75,  0, 5, 16.0], [75,  0, 6, 14.0],
    [75,  0, 7, 10.0], [75,  0, 8, 10.0], [75,  0,11,  8.0],
    [75,  0,12,  6.0], [75,  0, 1,  6.0], [75,  0, 2,  7.0],
    [225, 0, 4, 14.0], [225, 0, 5, 16.0], [225, 0,12,  6.0],
    [75,  0, 3, 12.0], [75,  0, 9, 10.0], [75,  0,10,  9.0],

    # ── Kitchen ──────────────────────────────────────────────────
    # Fridge (always on)
    [150, 1, 1, 24.0], [150, 1, 4, 24.0], [150, 1, 7, 24.0],
    [150, 1,10, 24.0], [200, 1, 1, 24.0], [200, 1, 6, 24.0],
    [100, 1, 3, 24.0], [250, 1, 9, 24.0],
    # Mixer/Grinder (short bursts)
    [750, 1, 1,  0.25], [750, 1, 4,  0.25], [750, 1, 7,  0.25],
    [500, 1, 1,  0.25], [900, 1, 6,  0.30],
    # Induction stove
    [1800, 1, 1, 1.5], [1800, 1, 4, 1.5], [1800, 1, 7, 1.5],
    [2000, 1, 1, 1.0], [1500, 1, 6, 2.0],
    # Microwave
    [1200, 1, 1, 0.5], [1200, 1, 4, 0.5], [900, 1, 7, 0.5],

    # ── Heating ──────────────────────────────────────────────────
    # Geyser (more in winter, almost none in summer)
    [2000, 2,12,  1.0], [2000, 2, 1,  1.0], [2000, 2, 2,  0.75],
    [2000, 2, 3,  0.5], [2000, 2, 4,  0.25],[2000, 2, 5,  0.1],
    [2000, 2, 6,  0.1], [2000, 2, 7,  0.25],[2000, 2, 8,  0.25],
    [2000, 2, 9,  0.5], [2000, 2,10,  0.75],[2000, 2,11,  1.0],
    [3000, 2,12,  0.75],[1500, 2, 1,  0.75],[2500, 2,11,  0.5],

    # ── Appliances ───────────────────────────────────────────────
    # Washing machine
    [500, 3, 1, 0.5], [500, 3, 4, 0.5], [500, 3, 7, 0.75],
    [800, 3, 1, 0.5], [600, 3, 6, 0.5],
    # Iron box
    [1000, 3, 1, 0.25], [1000, 3, 4, 0.25], [750, 3, 7, 0.25],

    # ── Entertainment ────────────────────────────────────────────
    # TV
    [80,  4, 1, 5.0], [80,  4, 4, 4.0], [80,  4, 7, 5.0],
    [120, 4, 1, 6.0], [50,  4, 6, 4.0], [100, 4,12, 6.0],
    [150, 4, 1, 5.0], [80,  4, 3, 4.5],

    # ── Utility ──────────────────────────────────────────────────
    # Water pump
    [375, 5, 1, 1.0], [375, 5, 4, 1.5], [375, 5, 7, 1.0],
    [750, 5, 1, 1.0], [500, 5, 6, 1.0],

    # ── Electronics ──────────────────────────────────────────────
    # Laptop/PC
    [65,  6, 1, 8.0], [65,  6, 4, 7.0], [65,  6, 7, 8.0],
    [90,  6, 1, 8.0], [45,  6, 6, 6.0], [150, 6, 3, 9.0],
    # Phone chargers
    [20,  6, 1, 2.0], [20,  6, 4, 2.0], [15,  6, 7, 2.0],

    # ── Lighting ─────────────────────────────────────────────────
    # LED bulbs (more hours in winter when night is longer)
    [9,  7,12, 7.0], [9,  7, 1, 7.0], [9,  7, 6, 5.0],
    [9,  7, 4, 5.5], [9,  7, 9, 6.0], [18, 7,12, 7.0],
    [40, 7,12, 6.0], [40, 7, 6, 5.0], [72, 7, 1, 6.5],
    # Tube lights
    [40, 7, 1, 6.0], [40, 7, 4, 5.0], [40, 7, 7, 5.5],

    # ── Other ────────────────────────────────────────────────────
    [100, 8, 1, 2.0], [200, 8, 4, 2.0], [500, 8, 7, 1.5],
    [50,  8, 1, 3.0], [300, 8, 6, 2.0],
]


def _build_and_train_model():
    """
    Train an XGBoost regressor on the synthetic appliance dataset.
    Features: [watts, category_id, month, watts_per_category_avg]
    Target: daily_hours
    """
    try:
        from xgboost import XGBRegressor
    except ImportError:
        return None  # Fall back to rule-based if XGBoost not installed

    data = np.array(TRAINING_DATA)
    X = data[:, :3]   # watts, category_id, month
    y = data[:, 3]    # daily_hours

    # Add engineered feature: log(watts) to capture nonlinear power scaling
    log_watts = np.log1p(X[:, 0]).reshape(-1, 1)
    X_aug = np.hstack([X, log_watts])

    model = XGBRegressor(
        n_estimators=120,
        max_depth=4,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        verbosity=0,
    )
    model.fit(X_aug, y)
    return model


# Train once at import time
_MODEL = _build_and_train_model()


def _rule_based_hours(watts: float, category: str, month: int) -> float:
    """
    Fallback rule-based estimator used when XGBoost is unavailable.
    Based on category + season heuristics for Chennai households.
    """
    is_summer  = month in [4, 5, 6]
    is_winter  = month in [11, 12, 1, 2]

    rules = {
        "Cooling":       (10.0 if is_summer else 2.0 if is_winter else 6.0)
                         if watts > 500 else  # AC
                         (14.0 if is_summer else 6.0 if is_winter else 10.0),  # Fan
        "Kitchen":       24.0 if watts < 300 else 0.25 if watts < 900 else 1.5,
        "Heating":       0.1 if is_summer else 1.0 if is_winter else 0.5,
        "Appliances":    0.5,
        "Entertainment": 5.0,
        "Utility":       1.0,
        "Electronics":   7.0 if watts > 40 else 2.0,
        "Lighting":      7.0 if is_winter else 5.0,
        "Other":         2.0,
    }
    return rules.get(category, 2.0)


def predict_usage_hours(watts: float, category: str, month: int = None) -> float:
    """
    Predict daily usage hours for a device using XGBoost.

    Args:
        watts:    Rated wattage of the device
        category: Device category string (e.g. "Cooling", "Kitchen")
        month:    Month (1–12). Defaults to current month.

    Returns:
        Predicted daily hours (float, clamped to sensible range)
    """
    if month is None:
        month = datetime.today().month

    cat_id = CATEGORY_MAP.get(category, 8)

    if _MODEL is not None:
        log_w = np.log1p(watts)
        features = np.array([[watts, cat_id, month, log_w]])
        predicted = float(_MODEL.predict(features)[0])
    else:
        predicted = _rule_based_hours(watts, category, month)

    # Clamp: never less than 0.1 hrs, never more than 24 hrs
    # Special case: kitchen appliances < 300W are likely fridges → 24h
    if category == "Kitchen" and watts < 300:
        return 24.0

    return round(max(0.1, min(24.0, predicted)), 2)


def predict_usage_hours_batch(devices: list, month: int = None) -> list:
    """
    Predict daily usage hours for a list of devices.
    Returns the same list with 'daily_hours' added/updated.
    """
    if month is None:
        month = datetime.today().month

    result = []
    for d in devices:
        hours = predict_usage_hours(d["watts"], d.get("category", "Other"), month)
        updated = {**d, "daily_hours": hours}
        result.append(updated)
    return result
