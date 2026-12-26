# Data Dictionary — Zippto Night Owl

> **Source:** Actual column inspection of files inside `data/raw/` (Dataset v1.1).  
> **Note:** Inferred data types reflect raw text patterns observed during Step 1 inspection. Final enforced dtypes will be applied during Step 2 (M1) cleaning.

---

## 1. `orders.csv` (340,249 data rows | 15 columns)

Primary fact table containing order transactions across 16 weeks (starting 3 August 2026 per `data/raw/README.md`), including delivered orders, cancelled orders, refund adjustment rows, and test orders.

| Column Name | Inferred Type (Raw → Target) | Null / Blank Count (Raw) | Observed Values / Examples | Description |
|---|---|---:|---|---|
| `order_id` | string | 0 | `O0070731`, `O0306630-R`, `T0255645` | Order identifier. Sample `REFUNDED` rows carry a `-R` suffix; sample `is_test=True` rows start with `T`. Check for exact duplicates and refund linking rules in M1. |
| `customer_id` | string (FK → `customers.customer_id`) | 0 | `C035633`, `C_TEST_QA` | Customer identifier who placed the order. Test rows may contain non-standard IDs such as `C_TEST_QA`. |
| `store_id` | string (FK → `stores.store_id`) | 0 | `SGUR06`, `SMUM04`, `SBEN02` | Dark store fulfilling the order. |
| `rider_id` | string (FK → `riders.rider_id`) | 0 | `RGUR039`, `RMUM037`, `RBEN045` | Delivery rider assigned to the order. |
| `city` | string | 0 | 13 distinct spellings (e.g. `Bengaluru`, `Bangalore`, `bengaluru `, `BLR`, `Bombay`, `Gurgaon`, `Hyd`) | City label as recorded at ingestion. Must be standardised to 4 canonical names (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`) in M1. |
| `created_at` | string → datetime (IST) | 0 | `2026-08-24T13:17:47Z`, `2026-11-10 18:02:19` | Order creation timestamp. Raw data mixes UTC (`Z`-suffixed ISO format) and non-`Z` timestamps. Must be converted/standardised to IST in M1. |
| `source_system` | string (categorical) | 0 | `'app'`, `'legacy_pos'` | Source system that generated the record; used with `created_at` format to verify UTC vs IST timestamps. |
| `status` | string (categorical) | 0 | `'DELIVERED'`, `'CANCELLED'`, `'REFUNDED'` | Order lifecycle status. `REFUNDED` rows represent refund adjustments. |
| `gmv` | float | 0 | `675.72`, `491.49`, `-369.65`, `1.0` | Gross Merchandise Value (INR) before discount. Negative for refund rows. |
| `discount` | float | 0 | `0.0` (sample rows) | Discount amount applied to the order (INR). |
| `delivery_fee` | float | 0 | `15.0`, `25.0`, `0.0` | Delivery fee charged to the customer (INR). |
| `promo_code` | string (nullable) | 280,899 | `'NIGHT15'`, `'SAVE15'`, blank | Promotional code applied to the order, if any. |
| `promised_minutes` | integer | 0 | `10`, `15` | Promised delivery SLA duration in minutes. |
| `delivered_minutes` | float (nullable) | 18,921 | `13.0`, `9.0`, `10.0`, blank | Actual delivery duration in minutes. Used with `promised_minutes` to determine on-time status. Blank rows to be verified in M1 (e.g., cancelled/refunded orders). |
| `is_test` | boolean (string in CSV) | 0 | `'True'`, `'False'` | Flag identifying QA/test orders that must be excluded in M1. |

---

## 2. `customers.csv` (42,000 data rows | 3 columns)

Customer dimension table.

| Column Name | Inferred Type | Null / Blank Count | Observed Values / Range | Description |
|---|---|---:|---|---|
| `customer_id` | string (PK) | 0 | 42,000 unique (`C000000` …) | Unique customer identifier. |
| `city` | string | 0 | `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` | Customer's home city (already clean/canonical). |
| `signup_date` | date (`YYYY-MM-DD`) | 0 | `2025-06-30` to `2026-08-03` | Date the customer signed up. |

---

## 3. `stores.csv` (28 data rows | 3 columns)

Store dimension table.

| Column Name | Inferred Type | Null / Blank Count | Observed Values / Range | Description |
|---|---|---:|---|---|
| `store_id` | string (PK) | 0 | 28 unique (7 per city: e.g., `SBEN00`–`SBEN06`) | Unique dark store identifier. |
| `city` | string | 0 | `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` | City where the store is located (clean/canonical). |
| `night_enabled` | boolean | 0 | `True` (16 stores: `00`–`03` per city), `False` (12 stores: `04`–`06` per city) | Whether the store operates during the night window (00:00–04:00 IST). Used in M2 for fixed night store cost allocation (including zero-order store-nights). |

---

## 4. `riders.csv` (240 data rows | 2 columns)

Rider dimension table.

| Column Name | Inferred Type | Null / Blank Count | Observed Values / Range | Description |
|---|---|---:|---|---|
| `rider_id` | string (PK) | 0 | 240 unique (e.g., `RBEN000` …) | Unique delivery rider identifier. |
| `city` | string | 0 | `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` | City the rider operates in (clean/canonical). |

---

## 5. `experiment_assignment.csv` (42,000 data rows | 3 columns)

A/B experiment assignment table for the night free-delivery experiment.

| Column Name | Inferred Type | Null / Blank Count | Observed Values / Range | Description |
|---|---|---:|---|---|
| `customer_id` | string (PK / FK → `customers.customer_id`) | 0 | 42,000 unique | Customer assigned to an experiment group. |
| `experiment_group` | string (categorical) | 0 | `'control'`, `'free_delivery'` | Experiment arm for the night free-delivery test. |
| `assigned_at` | date (`YYYY-MM-DD`) | 0 | `2026-09-28` (1 unique value) | Date customers were assigned to the experiment (launch date of night delivery / week 9). |

---

## 6. `cost_rider_by_hour.csv` (24 data rows | 2 columns)

Hourly rider cost lookup table.

| Column Name | Inferred Type | Null / Blank Count | Observed Values / Range | Description |
|---|---|---:|---|---|
| `hour` | integer (PK) | 0 | `0` to `23` | Hour of the day (IST) when the order was placed. |
| `rider_cost_per_order` | float | 0 | `58.0` (hrs 0–3), `42.0` (hrs 4–5, 22–23), `34.0` (hrs 6–21) | Rider payout/cost per order in INR for that hour. |

---

## 7. `cost_sheet.json` (4 keys)

Global unit-economics parameter file.

| Key | Value | Type | Meaning |
|---|---|---|---|
| `gross_margin_on_goods` | `0.22` | float | Gross margin share on goods (22% of `GMV - discount`). |
| `packaging_cost_per_order` | `7.0` | float | Packaging cost per order in INR. |
| `night_store_cost_per_store_per_night_inr` | `2300.0` | float | Fixed night operating cost per `night_enabled` store per night (00:00–04:00 IST) since launch, in INR. |
| `notes` | text | string | Official rule: `Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night's orders.` |

---

## 8. Official Definitions (from `data/raw/questions.md`)

- **Night:** Orders placed between `00:00` and `04:00` **IST**. Everything else is **Day**.
- **Since launch:** Orders placed on or after **28 September 2026, 00:00 IST** (week 9 onward).
- **Cleaned baseline:** Delivered orders only, with duplicates removed, test orders excluded, city spellings standardised, and timestamps converted to IST. Refunds are stored as separate negative rows linked by `order_id`.
- **Note on exact refund/cost join semantics:** In Step 2/3 (M1–M2), carefully verify how `order_id` with `-R` suffix maps to the original order row and confirm whether `04:00:00` IST boundary uses `[00:00, 04:00)`.
