SLABS = [
    {"limit": 200,          "rate": 0.0, "fixed": 0},
    {"limit": 400,          "rate": 1.5, "fixed": 30},
    {"limit": 1000,         "rate": 3.0, "fixed": 150},
    {"limit": float("inf"), "rate": 6.6, "fixed": 500},
]

def calculate_tneb_bill(units: float) -> dict:
    if units <= 0:
        return {"units": 0, "energy_charge": 0, "fixed_charge": 0, "total": 0, "slab": "0–200 (Free)", "effective_rate": 0}
    energy_charge = 0.0
    prev_limit = 0
    current_slab = SLABS[-1]
    for slab in SLABS:
        if units <= slab["limit"]:
            current_slab = slab
            break
    for slab in SLABS:
        if units <= prev_limit:
            break
        slab_units = min(units, slab["limit"]) - prev_limit
        energy_charge += slab_units * slab["rate"]
        prev_limit = slab["limit"]
        if units <= slab["limit"]:
            break
    fixed_charge = current_slab["fixed"]
    total = energy_charge + fixed_charge
    if units <= 200:
        label = "0–200 (Free tier)"
    elif units <= 400:
        label = "201–400 (₹1.5/unit)"
    elif units <= 1000:
        label = "401–1000 (₹3.0/unit)"
    else:
        label = "1000+ (₹6.6/unit)"
    return {
        "units": round(units, 1),
        "energy_charge": round(energy_charge, 2),
        "fixed_charge": fixed_charge,
        "total": round(total, 2),
        "slab": label,
        "effective_rate": round(total / units, 2) if units > 0 else 0,
    }

def get_slab_breakdown(units: float) -> list:
    limits = [0, 200, 400, 1000]
    rates  = [0.0, 1.5, 3.0, 6.6]
    labels = ["0–200 (Free)", "201–400", "401–1000", "1000+"]
    breakdown = []
    for i, (start, rate, label) in enumerate(zip(limits, rates, labels)):
        end = limits[i + 1] if i + 1 < len(limits) else units
        if units <= start:
            break
        slab_units = min(units, end) - start
        breakdown.append({"slab": label, "units": round(slab_units, 1), "rate": rate, "charge": round(slab_units * rate, 2)})
    return breakdown
