"""Deployment-ready entry point for free hosted demo (e.g., Streamlit Community Cloud).

- Runs portable, clearly labeled SYNTHETIC DEMO mode automatically when no
  real processed dataset or PostgreSQL database is configured, so the hosted
  app has ZERO dependency on a local laptop PostgreSQL instance.
- Local production analytics mode (`streamlit run app/streamlit_app.py`)
  continues to prefer real processed Parquet / PostgreSQL data first.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Signal hosted portable demo fallback ONLY via this deployment wrapper,
# while still permitting optional explicit DB_PASSWORD / DATABASE_URL override.
if not os.getenv("DATABASE_URL") and not os.getenv("DB_PASSWORD"):
    if not (PROJECT_ROOT / "data" / "processed" / "fact_orders.parquet").is_file():
        os.environ.setdefault("DEMO_MODE", "true")

from app.streamlit_app import main  # noqa: E402

if __name__ == "__main__":
    main()
