# Contributing to CommerceIQ

Thank you for your interest in contributing to **CommerceIQ**! Follow these guidelines to keep the codebase clean, reproducible, and trustworthy.

---

## 1. Ground Rules

- **No Fabricated Results:** Never commit invented KPIs, model accuracies, or fake screenshots. Clearly label any test fixture as synthetic.
- **No Raw Dataset or Secrets:** Never commit `.env`, `kaggle.json`, credentials, raw/processed Olist CSV/Parquet files, or `.joblib` binaries.
- **Grain & Terminology Discipline:**
  - Always distinguish **Item GMV**, **Freight Charges**, **Gross Order Value**, and **Customer Payments**.
  - Never describe GMV as profit or net revenue.
  - Always use `customer_unique_id` for retention, cohort, and RFM metrics.
  - Always exclude undelivered orders from late-delivery SLA denominators.
  - Keep future unobservable cohort months as `NULL`/`NaN` (never `0%`).

---

## 2. Development Workflow

1. Create a feature branch from `main` (e.g., `feat/add-rfm-export` or `fix/sql-view-guard`).
2. Set up a Python 3.11 virtual environment using [docs/INSTALLATION.md](INSTALLATION.md).
3. Make modular, well-typed changes with clear docstrings and logging.
4. Add or update unit tests in `tests/` using small, clearly labeled synthetic fixtures.
5. Run linting and tests before opening a pull request:
   ```powershell
   ruff check src database app tests
   pytest --cov=src --cov-report=term-missing
   ```

---

## 3. Code Style & Pull Requests

- Target **Python 3.11**, `line-length = 100`, double quotes (configured in [pyproject.toml](../pyproject.toml)).
- Keep commits focused and descriptive (`feat:`, `fix:`, `docs:`, `test:`, `ci:`).
- Open a pull request describing *what* changed, *why*, and paste real local test output.
- All GitHub Actions CI checks (`lint-and-test` and `postgres-integration`) must pass before merge.

---

## 4. Reporting Issues

Open a GitHub issue at [pallavi-lab88](https://github.com/pallavi-lab88) describing:
- OS & Python version
- Steps to reproduce
- Relevant error traceback (with any local credentials redacted)
