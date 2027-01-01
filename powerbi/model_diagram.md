# CommerceIQ – Power BI Star-Schema Model & Relationship Diagram

## 1. Relationship Diagram

All active relationships are **One-to-Many (`1:*`)** with **Single** cross-filter direction. There are **zero many-to-many** relationships, **zero bi-directional filters**, and **zero ambiguous filter paths**.

```mermaid
erDiagram
    DimDate ||--o{ FactOrders : "1:* Active (date_key -> purchase_date_key)"
    DimGeography ||--o{ DimCustomer : "1:* Active (zip_prefix)"
    DimGeography ||..o{ DimSeller : "1:* INACTIVE (zip_prefix – role-playing)"
    DimCustomer ||--o{ FactOrders : "1:* Active (customer_id)"
    FactOrders ||--o{ FactOrderItems : "1:* Active (order_id)"
    FactOrders ||--o{ FactPayments : "1:* Active (order_id)"
    FactOrders ||--o{ FactReviews : "1:* Active (order_id)"
    DimProduct ||--o{ FactOrderItems : "1:* Active (product_id)"
    DimSeller ||--o{ FactOrderItems : "1:* Active (seller_id)"
```

*(Plus two disconnected helper tables: `_Measures` for organized DAX measures and `CohortOffsets` containing `0..11` for the Cohort Retention matrix.)*

---

## 2. Exact Relationship Configuration Table

| From (1-Side) | To (*-Side) | Join Column(s) | Cardinality | Cross-Filter | Active? | Notes |
|---|---|---|---|---|---|---|
| `DimDate` | `FactOrders` | `date_key` → `purchase_date_key` | `1 : *` | Single | **Yes** | Mark `DimDate` as Date Table on `full_date` |
| `DimGeography` | `DimCustomer` | `geolocation_zip_code_prefix` → `customer_zip_code_prefix` | `1 : *` | Single | **Yes** | Customer geographic filtering |
| `DimGeography` | `DimSeller` | `geolocation_zip_code_prefix` → `seller_zip_code_prefix` | `1 : *` | Single | **No (Inactive)** | Prevents customer/seller ambiguity; activate via `USERELATIONSHIP` when needed |
| `DimCustomer` | `FactOrders` | `customer_id` → `customer_id` | `1 : *` | Single | **Yes** | Use `customer_unique_id` for retention/RFM |
| `FactOrders` | `FactOrderItems` | `order_id` → `order_id` | `1 : *` | Single | **Yes** | Date & Customer slicers flow cleanly to item grain |
| `FactOrders` | `FactPayments` | `order_id` → `order_id` | `1 : *` | Single | **Yes** | Payment-grain reconciliation & payment mix |
| `FactOrders` | `FactReviews` | `order_id` → `order_id` | `1 : *` | Single | **Yes** | Review-grain inspection; use `FactOrders[avg_review_score]` for order-level KPIs |
| `DimProduct` | `FactOrderItems` | `product_id` → `product_id` | `1 : *` | Single | **Yes** | Category & SKU slicing |
| `DimSeller` | `FactOrderItems` | `seller_id` → `seller_id` | `1 : *` | Single | **Yes** | Use `TREATAS` measures for seller review/SLA |

---

## 3. Why Single-Direction + `TREATAS` Eliminates Double Counting

1. **Order Totals Never Fan Out:** `[Total GMV]`, `[Total Orders]`, `[Total Payments]`, `[Average Order Value]`, and `[On-Time Delivery Rate]` evaluate strictly on `FactOrders` (1 row per `order_id`).
2. **Product & Seller Slices Stay Accurate:** `[Item GMV (Item Grain)]`, `[Category Sales Contribution]`, and `[Seller Orders]` evaluate strictly on `FactOrderItems`.
3. **Bridging Seller → Order Outcomes Safely:** Because `DimSeller -> FactOrderItems` does **not** filter `FactOrders` upward, seller review score, seller on-time %, and seller cancellation % use:
   ```dax
   TREATAS ( VALUES ( FactOrderItems[order_id] ), FactOrders[order_id] )
   ```
   This passes the seller's distinct `order_id` list safely to `FactOrders` without enabling global bi-directional cross-filtering.
4. **Customer Retention Discipline:** `DimCustomer` keeps `customer_id` as the technical PK for joining `FactOrders`, while every customer KPI (`[Unique Customers]`, `[Returning Customers]`, `[Repeat Purchase Rate]`, `[Cohort Retention %]`) groups strictly on **`customer_unique_id`**.
