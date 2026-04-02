"""
Notification Engine
Detects slab boundary crossings and usage alerts.
Fires as soon as projected units are computed.
"""

# TNEB slab boundaries (bi-monthly)
SLAB_BOUNDARIES = [
    {"units": 200,  "label": "Free tier ends",       "next_rate": 1.5,  "severity": "info"},
    {"units": 400,  "label": "₹1.5 → ₹3.0/unit",    "next_rate": 3.0,  "severity": "warning"},
    {"units": 1000, "label": "₹3.0 → ₹6.6/unit",    "next_rate": 6.6,  "severity": "critical"},
]


def check_notifications(current_kwh: float, projected_units: float,
                        days_elapsed: int, cycle_days: int = 60) -> list:
    """
    Check all alert conditions and return a list of notification dicts.
    Called immediately on app load — no user action needed.

    Each notification:
      {type, icon, title, message, severity}
    severity: "info" | "warning" | "critical"
    """
    notifications = []
    days_left = cycle_days - days_elapsed
    daily_rate = current_kwh / max(days_elapsed, 1)

    # ── 1. Slab crossing alert ────────────────────────────────────────────────
    # Find which slab the user is currently in vs projected slab
    def get_slab(units):
        if units <= 200:  return 0
        if units <= 400:  return 1
        if units <= 1000: return 2
        return 3

    current_slab    = get_slab(current_kwh)
    projected_slab  = get_slab(projected_units)

    if projected_slab > current_slab:
        # They will cross a boundary before cycle end
        boundary = SLAB_BOUNDARIES[current_slab]
        units_to_cross = boundary["units"] - current_kwh
        days_to_cross  = units_to_cross / daily_rate if daily_rate > 0 else 999

        slab_names = ["0–200 (Free)", "201–400 (₹1.5)", "401–1000 (₹3.0)", "1000+ (₹6.6)"]
        current_name   = slab_names[current_slab]
        projected_name = slab_names[projected_slab]

        if projected_slab == 3:  # Crossing into ₹6.6 — most critical
            notifications.append({
                "type":     "slab_critical",
                "icon":     "🚨",
                "title":    "DANGER: Entering ₹6.6/unit slab!",
                "message":  (f"You are projected to consume **{projected_units:.0f} units** this cycle, "
                             f"crossing the 1000-unit threshold in ~**{days_to_cross:.0f} days**. "
                             f"Every unit above 1000 costs **₹6.6** — reduce AC usage immediately to avoid a steep bill."),
                "severity": "critical",
            })
        elif projected_slab == 2:  # Crossing into ₹3.0
            notifications.append({
                "type":     "slab_warning",
                "icon":     "⚠️",
                "title":    "WARNING: Crossing into ₹3.0/unit slab",
                "message":  (f"Projected usage of **{projected_units:.0f} units** will cross 400 units in "
                             f"~**{days_to_cross:.0f} days**, moving you from {current_name} → {projected_name}. "
                             f"Reducing AC by 1 hr/day could keep you in the cheaper slab."),
                "severity": "warning",
            })
        elif projected_slab == 1:  # Crossing out of free tier
            notifications.append({
                "type":     "slab_info",
                "icon":     "💡",
                "title":    "INFO: Leaving free tier soon",
                "message":  (f"You will exhaust your **200 free units** in ~**{days_to_cross:.0f} days**. "
                             f"After that, units are billed at ₹1.5/unit."),
                "severity": "info",
            })

    # ── 2. High daily rate alert ──────────────────────────────────────────────
    if daily_rate > 25:
        notifications.append({
            "type":     "high_usage",
            "icon":     "🔥",
            "title":    "High daily consumption detected",
            "message":  (f"Your average is **{daily_rate:.1f} kWh/day** — "
                         f"significantly above the Chennai household average of ~17 kWh/day. "
                         f"Check if AC is running overnight or during unoccupied hours."),
            "severity": "warning",
        })

    # ── 3. On-track / safe notification ──────────────────────────────────────
    if projected_slab == current_slab and projected_units < 950:
        slab_names = ["0–200 (Free)", "201–400 (₹1.5)", "401–1000 (₹3.0)", "1000+ (₹6.6)"]
        notifications.append({
            "type":     "on_track",
            "icon":     "✅",
            "title":    "On track — no slab boundary at risk",
            "message":  (f"Projected **{projected_units:.0f} units** stays within "
                         f"**{slab_names[projected_slab]}** for the full cycle. "
                         f"Keep your current usage pattern."),
            "severity": "info",
        })

    return notifications
