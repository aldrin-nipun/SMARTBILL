# ⚡ SmartEBill Predictor

> Know your TNEB bill 30 days early. Save 20% monthly.

A Streamlit dashboard that predicts your Chennai TNEB electricity bill using simulated NILM (Non-Intrusive Load Monitoring) and 2026 slab rates. **No hardware needed — all data is simulated.**

---

## 🚀 Quick Start (5 minutes)

### 1. Install Python
Download from https://python.org (3.10 or newer)

### 2. Create a virtual environment (recommended)
```bash
python -m venv venv

# On Windows:
venv\Scripts\activate

# On Mac/Linux:
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the app
```bash
streamlit run app.py
```

Your browser will open automatically at **http://localhost:8501**

---

## 📁 Project Structure

```
smartebill/
├── app.py                        ← Main dashboard (run this)
├── requirements.txt
├── data/
│   └── devices.json              ← Auto-created on first run
├── utils/
│   ├── billing.py                ← TNEB 2026 slab calculator
│   ├── fake_data.py              ← Simulated Chennai household data
│   └── predictor.py              ← Bill prediction engine
└── pages/
    ├── 1_Device_Inventory.py     ← Manage appliances
    ├── 2_NILM_Analysis.py        ← Appliance disaggregation
    ├── 3_Bill_History.py         ← Historical trends
    └── 4_Savings_Advisor.py      ← Cost-cutting tips
```

---

## 📊 Pages

| Page | What it does |
|------|-------------|
| **Dashboard** (app.py) | Live bill prediction, trend chart, NILM pie, live feed |
| **Device Inventory** | Add/remove appliances, load analysis |
| **NILM Analysis** | Deep-dive appliance breakdown, waveform |
| **Bill History** | 365-day heatmap, monthly trends, what-if simulator |
| **Savings Advisor** | Personalised tips, solar estimator, slab guide |

---

## ⚡ TNEB 2026 Slab Rates (Bi-monthly)

| Units | Rate | Fixed Charge |
|-------|------|-------------|
| 0–200 | FREE | ₹0 |
| 201–400 | ₹1.5/unit | ₹30 |
| 401–1000 | ₹3.0/unit | ₹150 |
| 1000+ | ₹6.6/unit | ₹500 |

---

## 🔭 Roadmap

- **V1.0** (now) — Full simulated dashboard
- **V1.1** — ESP32 WebSocket live feed
- **V1.2** — XGBoost NILM model trained on real data
- **V2.0** — Mobile app + SMS alerts

---

## 👤 Author
Jagan A B · VIT Chennai · 2026
