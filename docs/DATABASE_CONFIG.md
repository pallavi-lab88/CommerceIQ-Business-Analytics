# CommerceIQ – Database Configuration Guide

CommerceIQ supports **PostgreSQL 16** as the primary analytical warehouse and a lightweight **SQLite demo/fallback database** so Streamlit and local testing work even when PostgreSQL is unavailable.

---

## 1. Environment Variables (`.env`)

Copy `.env.example` to `.env` and configure these variables (never commit `.env`):

| Variable | Example | Description |
|---|---|---|
| `DB_HOST` | `localhost` | PostgreSQL server host |
| `DB_PORT` | `5432` | PostgreSQL server port |
| `DB_NAME` | `commerceiq` | Target PostgreSQL database name |
| `DB_USER` | `commerceiq_user` | Database user |
| `DB_PASSWORD` | *(local secret)* | Required for PostgreSQL; never hardcoded in code |
| `DB_SCHEMA_RAW` | `raw` | Optional raw staging schema name |
| `DB_SCHEMA_ANALYTICS` | `analytics` | Warehouse star-schema & views schema |
| `DATABASE_URL` | *(optional)* | Full SQLAlchemy URI override (takes precedence if set) |
| `SQLITE_DEMO_PATH` | `data/sample/commerceiq_demo.db` | Lightweight SQLite DB path for demo mode |
| `DEMO_MODE` | `false` | Opt-in flag for clearly labeled synthetic demo mode |

Password masking is enforced in `src/config.py` (`mask_database_url()`) so secrets are never written to logs.

---

## 2. Option A: Native PostgreSQL 16 on Windows 11

1. Install PostgreSQL 16 from the official installer (include `psql` and `pgAdmin 4`).
2. Create the database and user in `psql` or pgAdmin:
   ```sql
   CREATE USER commerceiq_user WITH PASSWORD 'your_local_password';
   CREATE DATABASE commerceiq OWNER commerceiq_user;
   ```
3. Update `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` in `.env`.
4. Run the ETL pipeline (creates `analytics` schema, tables, constraints, indexes, and views automatically):
   ```powershell
   python -m src.ingestion.pipeline
   ```

---

## 3. Option B: Optional Docker Compose (PostgreSQL 16 Alpine)

Requires Docker Desktop (capped at `512m` RAM for Intel i5 / 8 GB laptops):

```powershell
Copy-Item .env.example .env
# Edit .env to set DB_PASSWORD
docker compose up -d
docker compose ps
```

`docker-compose.yml` automatically initializes [01_schema_postgres.sql](../sql/01_schema_postgres.sql) on first volume creation. Running the pipeline afterwards also applies/refreshes [02_analytical_views_postgres.sql](../sql/02_analytical_views_postgres.sql).

---

## 4. Option C: Lightweight SQLite / CSV Demo Mode (No PostgreSQL Required)

When PostgreSQL is not installed or unavailable:

```powershell
# Run full ETL on clearly labeled synthetic demo data -> SQLite DB + demo report
python -m src.ingestion.pipeline --demo

# Also export reporting CSVs (for CSV demo mode or Power BI exploration)
python -m src.ingestion.pipeline --demo --export-csv

# Or run the REAL Olist dataset into SQLite instead of PostgreSQL
python -m src.ingestion.pipeline --target sqlite
```

Demo data is saved to `data/sample/commerceiq_demo.db` and `data/sample/demo_processed/` with `data_source = 'SYNTHETIC_DEMO'`, completely separated from real Olist outputs in `data/processed/`.

---

## 5. Idempotency & Reconciliation Guarantees

- **PostgreSQL:** `load_bundle_to_postgres()` executes `TRUNCATE TABLE ... CASCADE` in reverse FK order followed by chunked inserts inside **one atomic transaction**, so rerunning the pipeline never creates duplicate rows or partial loads.
- **SQLite:** `load_bundle_to_sqlite()` atomically replaces each table inside a transaction, rebuilds indexes, and records run audit metadata.
- **Post-load verification:** Both loaders query `SELECT COUNT(*)` for every loaded table and raise a `RuntimeError` if any row count differs from the cleaned DataFrame.
- **Audit history:** Each run logs metadata to `etl_runs` and check-level outcomes to `data_quality_audit`.

---

## 6. Common Troubleshooting

| Issue | Resolution |
|---|---|
| `Database password is not set` | Copy `.env.example` to `.env` and populate `DB_PASSWORD`. |
| `connection refused` on port `5432` | Confirm PostgreSQL Windows service or Docker container is running. |
| Slow I/O inside OneDrive | Pause OneDrive sync for `data/`, `.venv/`, and `postgres_data/` or move `.venv` outside OneDrive. |
| Missing real Olist CSV files | Follow the manual Kaggle download instructions printed by the pipeline or [data/README.md](../data/README.md). |
