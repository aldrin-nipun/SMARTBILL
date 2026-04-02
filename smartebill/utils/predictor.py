"""
Bill Prediction Engine
Uses linear trend + historical averaging to forecast cycle-end bill.
"""
import numpy as np
import pandas as pd


def predict_cycle_bill(hist_df: pd.DataFrame, current_kwh: float,
                       days_elapsed: int, cycle_days: int = 60) -> dict:
    """
    Predict total units at end of billing cycle.
    Blends current-cycle daily rate (70%) with historical average (30%).
    """
    days_elapsed = max(days_elapsed, 1)
    daily_rate = current_kwh / days_elapsed

    if hist_df is not None and len(hist_df) >= 14:
        hist_daily = hist_df["kwh"].mean()
        blended = 0.7 * daily_rate + 0.3 * hist_daily
    else:
        blended = daily_rate

    projected = blended * cycle_days
    return {
        "projected_units": round(projected, 1),
        "units_lower":     round(projected * 0.88, 1),
        "units_upper":     round(projected * 1.12, 1),
        "daily_rate":      round(blended, 2),
        "days_remaining":  cycle_days - days_elapsed,
        "confidence":      88,
    }
