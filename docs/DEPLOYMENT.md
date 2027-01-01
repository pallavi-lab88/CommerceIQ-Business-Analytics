# CommerceIQ – Free Hosted Deployment Guide (Streamlit Community Cloud)

This guide explains how to deploy **CommerceIQ** optionally on **free Streamlit Community Cloud** (no credit card, no paid cloud services, **zero dependency on PostgreSQL running on your personal laptop**).

> **Approval & Data Guardrail:** No external deployment has been created automatically. Deploy only when you explicitly approve it. Full raw Olist CSVs, `.env`, credentials, and private data are **never** uploaded to the hosted environment.

---

## 1. Local Full-Data Mode vs. Hosted Portable Demo Mode

| Aspect | Local Full-Data Mode (`app/streamlit_app.py`) | Hosted Portable Demo Mode (`streamlit_app.py`) |
|---|---|---|
| **Primary Data Source** | Real Olist dataset (~100k orders) in PostgreSQL 16 or `data/processed/*.parquet` | Clearly labeled `SYNTHETIC_DEMO` dataset (300 orders, seed `42`, generated in memory) |
| **PostgreSQL Dependency** | Optional (PostgreSQL primary; SQLite/CSV fallback) | **None** — runs cleanly without any database server |
| **Visual Banner** | Green `Real Olist Dataset` badge | Prominent amber **SYNTHETIC DEMO MODE ACTIVE** banner on every page |
| **Memory Footprint** | Tuned for Intel i5 / 8 GB RAM (chunked I/O, Parquet, caching) | Tiny (< 50 MB data footprint; safe on free 1 GB Community Cloud tier) |
| **Forecasting & ML** | Trains on full real historical order series | Runs lightweight CPU demo fit on synthetic series (clearly not real Olist accuracy) |
| **Data Quality Page** | Displays real `reports/data_quality_report.json` | Displays live in-memory table health check (or `demo_data_quality_report.json`) |
| **Redistribution Safety** | Real CSVs kept strictly local (git-ignored) | Zero third-party raw dataset files redistributed |

---

## 2. Files Prepared for Deployment

- **Entry point:** [streamlit_app.py](../streamlit_app.py) — thin root wrapper that enables `DEMO_MODE=true` automatically when no `DATABASE_URL`, `DB_PASSWORD`, or real Parquet file is present (so local full-data mode stays unaffected).
- **Lean dependencies:** [requirements-deploy.txt](../requirements-deploy.txt) *(or standard [requirements.txt](../requirements.txt) — Community Cloud supports `requirements.txt` out of the box)*.
- **Streamlit theme & config:** [.streamlit/config.toml](../.streamlit/config.toml) (`headless = true`, `gatherUsageStats = false`, Navy/Indigo/Teal palette).
- **Caching & safe error handling:**
  - `load_cached_dataset()` uses **`@st.cache_resource`** so immutable real or synthetic data is loaded/generated **once per process** (zero pickling/copying or repeated synthetic regeneration).
  - Filtered views, filter bounds, shared Page 1/Page 8 insights payloads, and CSV export bytes use **`@st.cache_data`** keyed on lightweight immutable filter signatures (no full DataFrame hashing on widget clicks).
  - `app/streamlit_app.py` **lazy-imports only the currently selected page** module.
  - `app/pages_views/ai_forecasting.py` runs **only the selected ML analysis** via an on-demand radio selector and caches trained models with **`@st.cache_resource`** so models are never retrained on page refresh.

---

## 3. Step-by-Step Deployment on Streamlit Community Cloud (Free Tier)

1. Push the latest repository commits to `https://github.com/pallavi-lab88/CommerceIQ-Business-Analytics` (`main` branch).
2. Sign in to [share.streamlit.io](https://share.streamlit.io) with your GitHub account (`pallavi-lab88`).
3. Click **Create app → Yup, I have an app**:
   - **Repository:** `pallavi-lab88/CommerceIQ-Business-Analytics`
   - **Branch:** `main`
   - **Main file path:** `streamlit_app.py`
4. Open **Advanced settings**:
   - **Python version:** `3.11`
   - **Secrets (optional):** leave blank for portable synthetic demo mode. *(Do NOT paste personal laptop `localhost` DB credentials — they are unreachable from the cloud.)*
5. Click **Deploy** and wait ~2–3 minutes for container build and startup.

---

## 4. Post-Deployment Verification Checklist

Once the live URL appears (e.g., `https://<app-name>.streamlit.app`):
- [ ] Confirm the amber **SYNTHETIC DEMO MODE ACTIVE** banner appears on every page.
- [ ] Verify all 8 pages open without exceptions: Executive Overview, Sales Intelligence, Customer Intelligence, Seller Intelligence, Logistics Intelligence, AI Forecasting, Data Quality, Business Recommendations.
- [ ] Test Date, Category, State filters and **Reset Filters**.
- [ ] Test CSV download button on at least one table.
- [ ] Confirm no personal credentials, `localhost` errors, or private data appear in UI or app logs.

*(Do not list a live URL in `README.md` until you have deployed and personally opened the URL.)*
