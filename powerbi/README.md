# Power BI Implementation Package

This directory contains the complete, Git-friendly Power BI implementation package for **CommerceIQ** (no fabricated `.pbix` binary):

- [dax_measures.dax](dax_measures.dax) — 15 required + supporting reusable DAX measures with grain & format docs
- [power_query/](power_query/) — Parameterized Power Query M scripts for all 5 dimensions, 4 facts, and `CohortOffsets` (supports PostgreSQL & CSV fallback with zero hardcoded passwords)
- [theme.json](theme.json) — Enterprise Navy / Indigo / Teal Power BI theme
- [model_diagram.md](model_diagram.md) — Star-schema relationship diagram (single-direction `1:*`, inactive role-playing `DimSeller` geo link, `TREATAS` anti-ambiguity design)
- [dashboard_layout.md](dashboard_layout.md) — Wireframe & visual specs for all 6 dashboard pages
- [POWER_BI_SETUP.md](POWER_BI_SETUP.md) — Step-by-step Windows 11 `.pbip` build guide & SQL-to-Power-BI reconciliation checklist

> **Status:** Implementation package complete. Actual `.pbip` / `.pbix` creation and desktop visual verification must be performed locally in Microsoft Power BI Desktop.
