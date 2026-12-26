# Dataset Inventory â€” Zippto Night Owl

> **Step 1 Inspection Snapshot** | Source folder: `data/raw/` | Status: **Read-only inspection complete** (no raw files modified or cleaned).

## 1. Directory Structure Overview

Existing folders at project root:
- `data/raw/` â€” Contains all 9 original dataset and reference files (v1.1).
- `data/cleaned/` â€” Empty; reserved for cleaned outputs created in Step 2 (M1).
- `docs/` â€” Created in Step 1 for project documentation.

---

## 2. File Inventory (`data/raw/`)

| Filename | Format | Size (Bytes) | Size (KB / MB) | Total Lines (incl. header) | Data Rows | Columns | Primary Role |
|---|---|---|---|---:|---:|---:|---|
| `orders.csv` | CSV | 36,922,116 | 36,056.75 KB (35.21 MB) | 340,250 | 340,249 | 15 | Fact table: orders, refunds (negative rows), timestamps, fees, discounts, delivery times, test flags |
| `customers.csv` | CSV | 1,172,579 | 1,145.10 KB (1.12 MB) | 42,001 | 42,000 | 3 | Dimension table: customer profiles (`city`, `signup_date`) |
| `stores.csv` | CSV | 628 | 0.61 KB | 29 | 28 | 3 | Dimension table: stores (`city`, `night_enabled` flag) |
| `riders.csv` | CSV | 4,094 | 4.00 KB | 241 | 240 | 2 | Dimension table: riders (`city`) |
| `experiment_assignment.csv` | CSV | 1,260,629 | 1,231.08 KB (1.20 MB) | 42,001 | 42,000 | 3 | Experiment table: A/B assignment (`control` vs `free_delivery`) |
| `cost_sheet.json` | JSON | 324 | 0.32 KB | 6 | N/A | 4 keys | Unit economics parameters (gross margin %, packaging cost, night store fixed cost, formula note) |
| `cost_rider_by_hour.csv` | CSV | 208 | 0.20 KB | 25 | 24 | 2 | Cost lookup table: rider cost per order by hour of day (`0`â€“`23`) |
| `questions.md` | Markdown | 1,811 | 1.77 KB | 22 | N/A | N/A | Official problem statement: 12 business questions and metric definitions |
| `README.md` | Markdown | 810 | 0.79 KB | 11 | N/A | N/A | Dataset README (v1.1, India AI Open, Round 2, Data Analyst Build) |

> **Note:** All CSV files were verified to have consistent comma counts and readable plain-text encoding. No separate `refunds.csv` exists because refunds are stored inside `orders.csv` as separate rows (`status = 'REFUNDED'`, negative `gmv`).

---

## 3. Mapping of Required Data Entities

| Entity | Where Found | Notes |
|---|---|---|
| **Orders** | `data/raw/orders.csv` | Fact table with `DELIVERED`, `CANCELLED`, and `REFUNDED` rows |
| **Refunds** | `data/raw/orders.csv` | Stored as separate negative rows with `status = 'REFUNDED'` (sample ID pattern: `O0306630-R`) |
| **Customers** | `data/raw/customers.csv` | 42,000 unique `customer_id` rows |
| **Stores** | `data/raw/stores.csv` | 28 unique `store_id` rows across 4 cities (16 `night_enabled=True`, 12 `night_enabled=False`) |
| **Riders** | `data/raw/riders.csv` | 240 unique `rider_id` rows across 4 cities |
| **Experiment Assignments** | `data/raw/experiment_assignment.csv` | 42,000 unique `customer_id` rows (`control`, `free_delivery`), all `assigned_at = 2026-09-28` |
| **Unit Economics & Costs** | `data/raw/cost_sheet.json` & `data/raw/cost_rider_by_hour.csv` | Margin, packaging, fixed night store cost, and hourly rider cost |
| **Official Questions** | `data/raw/questions.md` | Present; defines Night (00:00â€“04:00 IST), Since Launch (`2026-09-28 00:00 IST`), and Q1â€“Q12 |

---

## 4. Reference Cost Files Snapshot

### 4.1 `cost_sheet.json`
```json
{
 "gross_margin_on_goods": 0.22,
 "packaging_cost_per_order": 7.0,
 "night_store_cost_per_store_per_night_inr": 2300.0,
 "notes": "Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night's orders."
}
```

### 4.2 `cost_rider_by_hour.csv` (Summary of all 24 hours)
| Hour Band (IST) | Hours Included | Rider Cost per Order (INR) |
|---|---|---:|
| Late Night | `0`, `1`, `2`, `3` | â‚¹58.00 |
| Early Morning / Late Evening | `4`, `5`, `22`, `23` | â‚¹42.00 |
| Daytime / Evening | `6`â€“`21` | â‚¹34.00 |

---

## 5. Initial Data Quality Observations (To Clean in Step 2 / M1)

> **Important:** Per Step 1 rules, no cleaning has been performed and no final business counts (such as duplicate row count or UTC row count for Q10/Q11) have been computed yet. Only structural patterns observed during schema inspection are recorded below.

1. **Inconsistent `city` spellings in `orders.csv` (13 distinct values for 4 cities):**
   - Bengaluru: `'Bengaluru'`, `'Bangalore'`, `'bengaluru '` (trailing space), `'BLR'`
   - Mumbai: `'Mumbai'`, `'mumbai'`, `'Bombay'`
   - Gurugram: `'Gurugram'`, `'gurugram'`, `'Gurgaon'`
   - Hyderabad: `'Hyderabad'`, `'hyderabad '` (trailing space), `'Hyd'`
2. **Mixed timestamp formats / timezones in `orders.csv` (`created_at`):**
   - UTC ISO-8601 format ending with `Z`, e.g., `2026-08-24T13:17:47Z` (associated with `source_system = 'legacy_pos'`).
   - Non-`Z` timestamp format, e.g., `2026-11-10 18:02:19` (associated with `source_system = 'app'`).
   - Full UTC-vs-IST verification and conversion to IST will be done in Step 2 (M1).
3. **Duplicate rows:**
   - Mentioned in `data/raw/README.md` and `data/raw/questions.md` (Q10). Exact duplicate detection and removal deferred to Step 2 (M1).
4. **Test orders:**
   - `is_test` contains both `'True'` and `'False'`.
   - Sample `is_test = True` row shows `order_id` prefix `T` (e.g., `T0255645`) and `customer_id = 'C_TEST_QA'`.
5. **Refund rows:**
   - Stored in `orders.csv` with `status = 'REFUNDED'` and negative `gmv` values.
   - Sample `REFUNDED` row uses `-R` suffix on `order_id` (e.g., `O0306630-R`), which will need to be stripped/linked to the base `order_id` carefully in Step 2 (M1).
6. **Missing / blank values in `orders.csv`:**
   - `promo_code`: `280,899` blank rows (expected when no promo code is applied).
   - `delivered_minutes`: `18,921` blank rows (verify against `CANCELLED` and `REFUNDED` statuses in Step 2).
   - All other 13 columns in `orders.csv` have `0` blank values.
   - All dimension tables (`customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`) have `0` blank values.

---

## 6. Missing Files / Issues / Environment Notes

- **Missing dataset files:** None. All files referenced in `data/raw/README.md` and `questions.md` are present and readable.
- **No separate `refunds.csv`:** Expected â€” refunds live inside `orders.csv`.
- **No SQL/notebook/Power BI files yet:** Expected at Step 1; to be built in subsequent milestones.
- **Note on Python execution in current shell:** Direct calls to `python` / `the configured Anaconda Python interpreter` encountered `Access is denied` in the current restricted terminal environment, though Anaconda (`the local Anaconda installation`) and Python 3.11 (`a local Python 3.11 installation`) are installed on the machine. Step 1 inspection was completed safely using read-only PowerShell file streaming. For Step 2 Jupyter/Python execution, verify which Python interpreter/environment has permissions in your terminal.

