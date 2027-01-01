# CommerceIQ – Installation & Execution Guide (Windows 11)

This guide walks through a clean installation of **CommerceIQ** on a Windows 11 laptop (Intel i5, 8 GB RAM) using free, open-source tooling.

---

## 1. Prerequisites

- **Python 3.11** from [python.org](https://www.python.org/downloads/windows/) — check **"Add python.exe to PATH"** during installation.
- **Git for Windows** ([git-scm.com](https://git-scm.com/download/win)).
- **PostgreSQL 16** (optional — pick **either** native Windows installer, Docker Desktop, or lightweight SQLite/CSV fallback mode).
- **Microsoft Power BI Desktop** (free, Microsoft Store) — only required to build the `.pbip` report locally.

> **OneDrive Performance Tip:** If this repository lives inside `OneDrive\Desktop`, pause OneDrive sync for `data/`, `.venv/`, and `postgres_data/` to avoid slow I/O or file-locking errors.

---

## 2. Clone / Initialize & Install Python Dependencies

Open **PowerShell** inside the project folder:

```powershell
cd "C:\path\to\CommerceIQ-Business-Analytics"

# Initialize local repo if not already cloned
git init -b main

# Create and activate virtual environment
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Upgrade pip and install dependencies (binary wheels for Windows)
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks script activation, run once for the current user:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

---

## 3. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set your local PostgreSQL settings (never commit `.env`):
```ini
DB_HOST=localhost
DB_PORT=5432
DB_NAME=commerceiq
DB_USER=commerceiq_user
DB_PASSWORD=your_local_password_here
```

---

## 4. Database Setup (Pick One Option)

### Option A: Docker Compose (PostgreSQL 16 Alpine, capped at 512 MB RAM)
```powershell
docker compose up -d
docker compose ps
```

### Option B: Native Windows PostgreSQL 16
Create the user and database in `psql` or pgAdmin:
```sql
CREATE USER commerceiq_user WITH PASSWORD 'your_local_password_here';
CREATE DATABASE commerceiq OWNER commerceiq_user;
```

### Option C: No PostgreSQL Installed (SQLite / CSV Fallback)
Skip database setup entirely and use `--target sqlite`, `--skip-db`, or `--demo` in Step 6.

---

## 5. Download the Real Olist Dataset

Full raw CSVs are **not** bundled in this repository.
1. Open: [Kaggle – Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/olistbr/brazilian-ecommerce)
2. Download the ZIP archive (free Kaggle account required).
3. Extract all **9 CSV files** directly into `data/raw/`. See [data/README.md](../data/README.md) for the exact file checklist.

*(Optional if Kaggle CLI is already configured on your machine: `python -m src.ingestion.pipeline --download --skip-db`.)*

---

## 6. Run Tests, ETL, Analytics & ML Pipelines

```powershell
# 1. Lint & run automated unit tests (33 tests, synthetic fixtures only)
ruff check src database app tests
pytest --cov=src --cov-report=term-missing

# 2A. Quick preview with clearly labeled SYNTHETIC DEMO data (no Postgres or Kaggle needed)
python -m src.ingestion.pipeline --demo --export-csv
python -m src.insights.generator --source demo
python -m src.forecasting.pipeline --source demo

# 2B. Real Olist dataset workflow (after placing all 9 CSVs into data/raw/)
python -m src.ingestion.pipeline --export-csv        # PostgreSQL + Parquet + CSV + DQ Report
python -m src.insights.generator --source postgres   # Real Executive Insights Report
python -m src.forecasting.pipeline --source postgres # Real ML models, metrics & Plotly HTML charts
```

---

## 7. Launch Streamlit Dashboard

```powershell
streamlit run app/streamlit_app.py
```

Open `http://localhost:8501` in your browser. If you have not loaded real Olist CSVs yet, toggle **Preview Synthetic Demo Mode** in the left sidebar (a prominent amber banner labels all demo data clearly).

---

## 8. Power BI Setup

See [powerbi/POWER_BI_SETUP.md](../powerbi/POWER_BI_SETUP.md) for importing all 10 Power Query M scripts, configuring the single-direction star schema, applying `powerbi/theme.json`, loading `powerbi/dax_measures.dax`, and reconciling all 17 KPIs against [powerbi/SQL_RECONCILIATION_QUERY.sql](../powerbi/SQL_RECONCILIATION_QUERY.sql).

---

## 9. Common Troubleshooting

| Issue | Fix |
|---|---|
| `py -3.11` not found | Install Python 3.11 from python.org with *"Add python.exe to PATH"* checked, then reopen PowerShell. |
| `Database password is not set` | Copy `.env.example` to `.env` and populate `DB_PASSWORD`. |
| `psycopg2` connection refused | Confirm PostgreSQL Windows service or `docker compose ps` is healthy on port `5432`. |
| Slow I/O or file lock errors | Pause OneDrive sync for `.venv/` and `data/` folders. |
| `Missing required Olist CSV file(s)` | Confirm all 9 CSV files are extracted directly inside `data/raw/` (not inside a nested subfolder). |
