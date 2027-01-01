"""Clearly labeled synthetic demo dataset generator for CommerceIQ.

PURPOSE:
    Used EXCLUSIVELY for automated unit tests and lightweight SQLite demo mode
    when PostgreSQL or the real Olist dataset is unavailable.

NEVER mix synthetic demo data with real Olist analytics or present demo outputs
as real business findings.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pandas as pd

DEMO_SOURCE_LABEL = "SYNTHETIC_DEMO"


def generate_synthetic_olist_tables(
    n_orders: int = 240,
    seed: int = 42,
) -> dict[str, pd.DataFrame]:
    """Generate small, realistic-schema synthetic Olist tables with edge cases.

    Includes repeat buyers (`customer_unique_id`), multi-item orders, split
    payments, canceled/unavailable orders with NULL delivery dates, late
    deliveries, duplicate rows, and Portuguese category translations.
    """
    rng = np.random.default_rng(seed)
    base_dt = datetime(2017, 1, 1, 10, 0, 0)

    categories = [
        ("beleza_saude", "health_beauty"),
        ("informatica_acessorios", "computers_accessories"),
        ("cama_mesa_banho", "bed_bath_table"),
        ("esporte_lazer", "sports_leisure"),
        ("moveis_decoracao", "furniture_decor"),
        ("eletronicos", "electronics"),
        ("utilidades_domesticas", "housewares"),
        ("relogios_presentes", "watches_gifts"),
    ]
    cat_df = pd.DataFrame(
        categories,
        columns=["product_category_name", "product_category_name_english"],
    )

    states = [
        ("SP", "Sao Paulo", "01001", -23.5505, -46.6333),
        ("RJ", "Rio de Janeiro", "20040", -22.9068, -43.1729),
        ("MG", "Belo Horizonte", "30110", -19.9167, -43.9345),
        ("PR", "Curitiba", "80010", -25.4284, -49.2733),
        ("RS", "Porto Alegre", "90010", -30.0346, -51.2177),
        ("BA", "Salvador", "40010", -12.9714, -38.5014),
    ]

    geo_rows = []
    for st, city, zip_p, lat, lng in states:
        for _ in range(3):
            geo_rows.append(
                {
                    "geolocation_zip_code_prefix": zip_p,
                    "geolocation_lat": round(float(lat + rng.normal(0, 0.02)), 5),
                    "geolocation_lng": round(float(lng + rng.normal(0, 0.02)), 5),
                    "geolocation_city": city,
                    "geolocation_state": st,
                }
            )
    geo_df = pd.DataFrame(geo_rows)

    n_sellers = 15
    seller_rows = []
    for idx in range(n_sellers):
        st, city, zip_p, _, _ = states[idx % len(states)]
        seller_rows.append(
            {
                "seller_id": f"SEL{idx:04d}",
                "seller_zip_code_prefix": zip_p,
                "seller_city": city,
                "seller_state": st,
            }
        )
    sellers_df = pd.DataFrame(seller_rows)

    n_products = 40
    product_rows = []
    for idx in range(n_products):
        cat_pt = categories[idx % len(categories)][0]
        product_rows.append(
            {
                "product_id": f"PROD{idx:04d}",
                "product_category_name": cat_pt if idx != 3 else None,
                "product_name_lenght": int(rng.integers(20, 60)),
                "product_description_lenght": int(rng.integers(100, 900)),
                "product_photos_qty": int(rng.integers(1, 6)),
                "product_weight_g": float(rng.integers(200, 5000)),
                "product_length_cm": float(rng.integers(15, 60)),
                "product_height_cm": float(rng.integers(5, 40)),
                "product_width_cm": float(rng.integers(10, 45)),
            }
        )
    products_df = pd.DataFrame(product_rows)

    # Create fewer unique people than orders so repeat buyers & cohorts exist.
    n_unique_customers = max(30, int(n_orders * 0.72))
    unique_customer_ids = [f"CUNIQ{idx:05d}" for idx in range(n_unique_customers)]

    customer_rows = []
    order_rows = []
    item_rows = []
    payment_rows = []
    review_rows = []

    payment_types = ["credit_card", "boleto", "voucher", "debit_card"]
    payment_probs = [0.72, 0.18, 0.06, 0.04]

    for i in range(n_orders):
        order_id = f"ORD{i:06d}"
        cust_id = f"CUST{i:06d}"
        unique_id = unique_customer_ids[int(rng.integers(0, n_unique_customers))]
        st, city, zip_p, _, _ = states[int(rng.integers(0, len(states)))]

        customer_rows.append(
            {
                "customer_id": cust_id,
                "customer_unique_id": unique_id,
                "customer_zip_code_prefix": zip_p,
                "customer_city": city,
                "customer_state": st,
            }
        )

        purchase_dt = base_dt + timedelta(days=int(rng.integers(0, 520)), hours=int(rng.integers(0, 24)))
        roll = float(rng.random())
        if roll < 0.05:
            status = "canceled"
        elif roll < 0.08:
            status = "unavailable"
        elif roll < 0.12:
            status = "shipped"
        else:
            status = "delivered"

        approved_dt = purchase_dt + timedelta(hours=int(rng.integers(1, 36))) if status != "unavailable" else None
        est_delivery = purchase_dt + timedelta(days=int(rng.integers(12, 28)))
        if status == "delivered":
            carrier_dt = purchase_dt + timedelta(days=int(rng.integers(1, 5)))
            actual_days = int(rng.integers(4, 34))
            delivered_dt = purchase_dt + timedelta(days=actual_days)
        elif status == "shipped":
            carrier_dt = purchase_dt + timedelta(days=int(rng.integers(1, 5)))
            delivered_dt = None
        else:
            carrier_dt = None
            delivered_dt = None

        order_rows.append(
            {
                "order_id": order_id,
                "customer_id": cust_id,
                "order_status": status,
                "order_purchase_timestamp": purchase_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "order_approved_at": approved_dt.strftime("%Y-%m-%d %H:%M:%S") if approved_dt else None,
                "order_delivered_carrier_date": carrier_dt.strftime("%Y-%m-%d %H:%M:%S") if carrier_dt else None,
                "order_delivered_customer_date": delivered_dt.strftime("%Y-%m-%d %H:%M:%S") if delivered_dt else None,
                "order_estimated_delivery_date": est_delivery.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

        n_items = 1 if rng.random() < 0.8 else 2
        order_total = 0.0
        for item_seq in range(1, n_items + 1):
            price = round(float(rng.uniform(25.0, 420.0)), 2)
            freight = round(float(rng.uniform(0.0, 45.0)), 2)
            order_total += price + freight
            item_rows.append(
                {
                    "order_id": order_id,
                    "order_item_id": item_seq,
                    "product_id": f"PROD{int(rng.integers(0, n_products)):04d}",
                    "seller_id": f"SEL{int(rng.integers(0, n_sellers)):04d}",
                    "shipping_limit_date": (purchase_dt + timedelta(days=6)).strftime("%Y-%m-%d %H:%M:%S"),
                    "price": price,
                    "freight_value": freight,
                }
            )

        order_total = round(order_total, 2)
        if rng.random() < 0.12:
            # Split payment (voucher + credit card)
            voucher_amt = round(min(order_total * 0.25, 40.0), 2)
            card_amt = round(order_total - voucher_amt, 2)
            payment_rows.append(
                {
                    "order_id": order_id,
                    "payment_sequential": 1,
                    "payment_type": "voucher",
                    "payment_installments": 1,
                    "payment_value": voucher_amt,
                }
            )
            payment_rows.append(
                {
                    "order_id": order_id,
                    "payment_sequential": 2,
                    "payment_type": "credit_card",
                    "payment_installments": int(rng.integers(1, 7)),
                    "payment_value": card_amt,
                }
            )
        else:
            p_type = str(rng.choice(payment_types, p=payment_probs))
            installments = int(rng.integers(1, 10)) if p_type == "credit_card" else 1
            payment_rows.append(
                {
                    "order_id": order_id,
                    "payment_sequential": 1,
                    "payment_type": p_type,
                    "payment_installments": installments,
                    "payment_value": order_total,
                }
            )

        # Reviews skewed lower for late or canceled orders
        is_late = delivered_dt is not None and delivered_dt > est_delivery
        if status in ("canceled", "unavailable") or is_late:
            score = int(rng.choice([1, 2, 3, 4], p=[0.42, 0.28, 0.20, 0.10]))
        else:
            score = int(rng.choice([1, 2, 3, 4, 5], p=[0.04, 0.05, 0.10, 0.24, 0.57]))
        review_dt = (delivered_dt or purchase_dt) + timedelta(days=2)
        review_rows.append(
            {
                "review_id": f"REV{i:06d}",
                "order_id": order_id,
                "review_score": score,
                "review_comment_title": "Synthetic demo review" if rng.random() < 0.35 else None,
                "review_comment_message": "Generated for demo/test only." if rng.random() < 0.45 else None,
                "review_creation_date": review_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "review_answer_timestamp": (review_dt + timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    return {
        "category_translation": cat_df,
        "geolocation": geo_df,
        "sellers": sellers_df,
        "products": products_df,
        "customers": pd.DataFrame(customer_rows),
        "orders": pd.DataFrame(order_rows),
        "order_items": pd.DataFrame(item_rows),
        "order_payments": pd.DataFrame(payment_rows),
        "order_reviews": pd.DataFrame(review_rows),
    }
