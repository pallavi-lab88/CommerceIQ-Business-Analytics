"""Enterprise Navy / White / Indigo / Teal design system for CommerceIQ Streamlit UI."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

# Accessible colorblind-friendly palette
NAVY = "#0F172A"
SLATE_DARK = "#1E293B"
SLATE = "#475569"
SLATE_LIGHT = "#94A3B8"
BORDER = "#E2E8F0"
SURFACE = "#FFFFFF"
BG = "#F8FAFC"
INDIGO = "#4F46E5"
INDIGO_SOFT = "#EEF2FF"
TEAL = "#0D9488"
TEAL_SOFT = "#CCFBF1"
AMBER = "#D97706"
AMBER_SOFT = "#FEF3C7"
ROSE = "#BE123C"
ROSE_SOFT = "#FFE4E6"

CHART_SEQUENCE = [INDIGO, TEAL, NAVY, "#6366F1", "#14B8A6", AMBER, SLATE, ROSE]


def inject_custom_css() -> None:
    """Apply clean enterprise typography, KPI cards, spacing, and accessible banners."""
    st.markdown(
        f"""
        <style>
        /* Layout & typography */
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1400px;
        }}
        h1, h2, h3 {{
            color: {NAVY};
            font-weight: 700;
            letter-spacing: -0.02em;
        }}
        /* Sidebar navy styling */
        section[data-testid="stSidebar"] {{
            background-color: {NAVY};
            border-right: 1px solid {SLATE_DARK};
        }}
        section[data-testid="stSidebar"] h1,
        section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] div[data-testid="stMarkdownContainer"] {{
            color: #E2E8F0;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] span,
        section[data-testid="stSidebar"] div[data-baseweb="input"] input {{
            color: {NAVY};
        }}
        section[data-testid="stSidebar"] span[data-baseweb="tag"] span {{
            color: #FFFFFF;
        }}
        section[data-testid="stSidebar"] .stButton > button {{
            background-color: {SLATE_DARK};
            color: #F8FAFC;
            border: 1px solid #334155;
            border-radius: 8px;
            width: 100%;
            font-weight: 600;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            background-color: {INDIGO};
            border-color: {INDIGO};
            color: #FFFFFF;
        }}
        section[data-testid="stSidebar"] hr {{
            border-color: #334155;
        }}
        /* KPI cards */
        .ciq-kpi-card {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-left: 4px solid {INDIGO};
            border-radius: 10px;
            padding: 1rem 1.15rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
            height: 100%;
        }}
        .ciq-kpi-card.teal {{
            border-left-color: {TEAL};
        }}
        .ciq-kpi-card.navy {{
            border-left-color: {NAVY};
        }}
        .ciq-kpi-card.amber {{
            border-left-color: {AMBER};
        }}
        .ciq-kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: {SLATE};
            margin-bottom: 0.35rem;
        }}
        .ciq-kpi-value {{
            font-size: 1.55rem;
            font-weight: 700;
            color: {NAVY};
            line-height: 1.2;
        }}
        .ciq-kpi-sub {{
            font-size: 0.78rem;
            color: {SLATE};
            margin-top: 0.25rem;
        }}
        /* Banners */
        .ciq-demo-banner {{
            background: {AMBER_SOFT};
            border: 1px solid #F59E0B;
            border-left: 5px solid {AMBER};
            color: #78350F;
            padding: 0.75rem 1rem;
            border-radius: 8px;
            font-size: 0.9rem;
            font-weight: 600;
            margin-bottom: 1rem;
        }}
        .ciq-period-pill {{
            display: inline-block;
            background: {INDIGO_SOFT};
            color: {INDIGO};
            border: 1px solid #C7D2FE;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            margin-right: 0.4rem;
            margin-bottom: 0.6rem;
        }}
        .ciq-period-pill.real {{
            background: {TEAL_SOFT};
            color: #115E59;
            border-color: #99F6E4;
        }}
        .ciq-section-note {{
            font-size: 0.85rem;
            color: {SLATE};
            margin-top: -0.35rem;
            margin-bottom: 0.9rem;
        }}
        .ciq-insight-card {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-radius: 10px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.75rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
        }}
        .ciq-badge {{
            display: inline-block;
            padding: 0.15rem 0.55rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            margin-right: 0.5rem;
        }}
        .ciq-badge-HIGH {{ background: {ROSE_SOFT}; color: {ROSE}; }}
        .ciq-badge-MEDIUM {{ background: {AMBER_SOFT}; color: #92400E; }}
        .ciq-badge-LOW {{ background: {TEAL_SOFT}; color: #115E59; }}
        .ciq-disclaimer {{
            font-size: 0.78rem;
            color: {SLATE};
            border-top: 1px solid {BORDER};
            padding-top: 0.75rem;
            margin-top: 2rem;
        }}
        /* Responsive mobile adjustments */
        @media (max-width: 768px) {{
            .block-container {{
                padding-left: 0.9rem;
                padding-right: 0.9rem;
                padding-top: 1rem;
            }}
            .ciq-kpi-card {{
                padding: 0.75rem 0.9rem;
                margin-bottom: 0.5rem;
            }}
            .ciq-kpi-value {{
                font-size: 1.25rem;
            }}
            h1 {{
                font-size: 1.55rem;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    subtitle: str = "",
    accent: str = "indigo",
) -> None:
    """Render an accessible styled KPI card."""
    accent_cls = "" if accent == "indigo" else f" {accent}"
    sub_html = f'<div class="ciq-kpi-sub">{subtitle}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="ciq-kpi-card{accent_cls}">
            <div class="ciq-kpi-label">{label}</div>
            <div class="ciq-kpi-value">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(
    title: str,
    subtitle: str,
    data_source: str,
    date_range_text: str,
    filtered_orders_count: int | None = None,
) -> None:
    """Render consistent page title, dataset period badge, and optional demo notice."""
    if data_source == "SYNTHETIC_DEMO":
        st.markdown(
            '<div class="ciq-demo-banner">'
            "SYNTHETIC DEMO MODE ACTIVE — Displaying clearly labeled synthetic records for "
            "application preview only. Extract the real Olist CSVs into data/raw/ and run the ETL "
            "pipeline to analyze real historical orders."
            "</div>",
            unsafe_allow_html=True,
        )

    st.markdown(f"# {title}")
    st.markdown(f'<div class="ciq-section-note">{subtitle}</div>', unsafe_allow_html=True)

    source_cls = "real" if data_source == "OLIST_REAL" else ""
    source_label = "Real Olist Dataset" if data_source == "OLIST_REAL" else data_source
    orders_pill = (
        f'<span class="ciq-period-pill">{filtered_orders_count:,} Filtered Orders</span>'
        if filtered_orders_count is not None
        else ""
    )
    st.markdown(
        f'<span class="ciq-period-pill {source_cls}">{source_label}</span>'
        f'<span class="ciq-period-pill">Period: {date_range_text}</span>'
        f"{orders_pill}",
        unsafe_allow_html=True,
    )


def style_plotly_fig(fig: go.Figure, height: int = 360) -> go.Figure:
    """Apply consistent CommerceIQ typography, margins, gridlines, and accessible palette."""
    fig.update_layout(
        height=height,
        template="plotly_white",
        font=dict(family="Inter, Segoe UI, Arial, sans-serif", color=NAVY, size=12),
        title=dict(font=dict(size=15, color=NAVY), x=0.0, xanchor="left"),
        margin=dict(l=20, r=20, t=50, b=20),
        plot_bgcolor=SURFACE,
        paper_bgcolor=SURFACE,
        colorway=CHART_SEQUENCE,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(size=11),
        ),
        xaxis=dict(showgrid=False, linecolor=BORDER),
        yaxis=dict(gridcolor="#F1F5F9", linecolor=BORDER),
    )
    return fig


def render_financial_disclaimer() -> None:
    """Consistent footer financial terminology reminder across pages."""
    st.markdown(
        '<div class="ciq-disclaimer">'
        "<strong>Methodology Note:</strong> Item GMV (sum of product prices), Freight Charges, "
        "Gross Order Value (Items + Freight), and Customer Payments are tracked separately. "
        "<strong>GMV is NOT company profit or net revenue</strong> — the Olist dataset does not "
        "contain COGS, marketplace commissions, refunds, marketing spend, or operating costs. "
        "Repeat purchase, RFM, and cohort metrics strictly use person-level <code>customer_unique_id</code>."
        "</div>",
        unsafe_allow_html=True,
    )
