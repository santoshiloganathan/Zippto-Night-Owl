# M5 — Interactive Power BI Dashboard Guide (Zippto Night Owl)

> **Build status:** Power BI Desktop **`2.161.851.0`** is installed and opens **`dashboard/Zippto_Night_Owl.pbip`** locally while signed out.  
> - **Page 1 (`Executive Overview`):** **Complete & approved** (7 KPI cards, 4 charts, 5 slicers — 0 errors).  
> - **Page 2 (`Night Unit Economics`):** **Complete & approved** (6 KPI cards, 5 visuals, 6 slicers — 0 errors).  
> - **Page 3 (`Experiment Analysis`):** **Complete & approved** (6 KPI cards, 3 charts, 2 M4 reference tables, 4 slicers — 0 errors).  
> - **Page 4 (`City & Customer Insights`):** **Built & validated** (`src/add_pbip_page4.py`, 10 new inline measures, 80 total TMDL measures, 0 bad, 77 JSON/PBIR files with 0 schema errors) — pending user review.  
> - **Final `.pbix`:** After reviewing Page 4, use **File → Save as → `dashboard/Zippto_Night_Owl_Dashboard.pbix`**.

---

## 1. Install Microsoft Power BI Desktop (Official Source)

Install via `winget` (requires Administrator confirmation):

```powershell
winget install --id Microsoft.PowerBI --source winget --accept-package-agreements --accept-source-agreements
```

*(Alternatively install from the Microsoft Store or `https://powerbi.microsoft.com/desktop/`.)*

---

## 2. Data Sources (Read-Only, Actual M1–M4 Outputs Only)

| Power BI Table Name | Source File | Rows | Role |
|---|---|---:|---|
| `fact_orders` | `data/cleaned/orders_cleaned.csv` | 316,981 | Primary order fact table (DELIVERED, IST, deduplicated) |
| `fact_refunds` | `data/cleaned/refunds_cleaned.csv` | 10,005 | Refund fact linked 1:0..1 on original `order_id` |
| `fact_store_night_grid` | `outputs/tables/store_night_grid.csv` | 896 | Complete `16 stores × 56 nights` fixed-cost grid (incl. zero-order nights) |
| `Dim_Customers` | `data/raw/customers.csv` **merged 1:1** in Power Query with `data/raw/experiment_assignment.csv` on `customer_id` | 42,000 | Customer dimension + `experiment_group` (`control` / `free_delivery`) |
| `Dim_Stores` | `data/raw/stores.csv` | 28 | Store dimension (`16 night_enabled = TRUE`, `12 FALSE`) |
| `Dim_Riders` | `data/raw/riders.csv` | 240 | Rider dimension |
| `Dim_Hour` | `data/raw/cost_rider_by_hour.csv` + derived column `hour_band = IF(hour < 4, "Night", "Day")` | 24 | Hour lookup (`0–23 IST`) + rider tariff |
| `Dim_City` | Power Query distinct `{Bengaluru, Gurugram, Hyderabad, Mumbai}` | 4 | Conformed city dimension (prevents ambiguous filter paths!) |
| `Dim_Date` | DAX calculated table (see [DAX_Measures.md](DAX_Measures.md)) | 112 | Date dimension (`2026-08-03` to `2026-11-22`, Weeks `1–16`) |
| `Ref_Experiment_Tests` | `outputs/tables/experiment_statistical_tests.csv` | 10 | Disconnected display table for verified SciPy CIs & p-values |
| `Ref_Experiment_Balance` | `outputs/tables/experiment_balance_checks.csv` | 7 | Disconnected display table for SRM & balance checks |

> **Important:** Do **NOT** import `data/raw/orders.csv`. Use only cleaned M1 outputs. Set `fact_orders[city]`, `Dim_Stores[city]`, `Dim_Customers[city]`, and `Dim_Riders[city]` as single-direction relationships through **`Dim_City`** (or filter `fact_orders` via `Dim_City` and keep inactive relationships on secondary city columns to avoid ambiguity).

---

## 3. Star-Schema Relationships (Zero Many-to-Many!)

```text
          Dim_Date (1) ──────► (*) fact_orders (*) ◄────── (1) Dim_Customers
              │                         │   ▲                  [incl. experiment_group]
              │ (1)                     │   │ (1)
              ▼                         │   └──── Dim_Hour (1) [hour, hour_band, rider_cost]
     fact_store_night_grid (*)          │
              ▲                         │ (1)
              │ (*)                     ▼ (0..1)
          Dim_Stores (1) ◄───────── fact_refunds
              │ (1)                 [order_id unique -> single-direction!]
              ▼
         Dim_City (1) ──► (*) fact_orders
```

| From (1-side) | To (*-side / 0..1) | Cardinality | Cross-filter Direction | Why Safe |
|---|---|---|---|---|
| `Dim_Customers[customer_id]` | `fact_orders[customer_id]` | `1 : *` | Single (`Dim → Fact`) | Preserves all `42,000` assigned users including 0-order users |
| `Dim_Stores[store_id]` | `fact_orders[store_id]` | `1 : *` | Single (`Dim → Fact`) | `28` unique stores |
| `Dim_Stores[store_id]` | `fact_store_night_grid[store_id]` | `1 : *` | Single (`Dim → Fact`) | Includes all 16 night-enabled stores |
| `Dim_Riders[rider_id]` | `fact_orders[rider_id]` | `1 : *` | Single (`Dim → Fact`) | `240` unique riders |
| `Dim_Hour[hour]` | `fact_orders[hour_ist]` | `1 : *` | Single (`Dim → Fact`) | Exact rider cost tariff (`₹58 / ₹42 / ₹34`) |
| `Dim_Date[Date]` | `fact_orders[order_date_ist]` | `1 : *` | Single (`Dim → Fact`) | Consistent `112`-day calendar (`W1–W16`) |
| `Dim_Date[Date]` | `fact_store_night_grid[order_date_ist]` | `1 : *` | Single (`Dim → Fact`) | Keeps fixed store cost accurate when filtering dates/weeks |
| `Dim_City[city]` | `fact_orders[city]` | `1 : *` | Single (`Dim → Fact`) | Conformed city slicer |
| `Dim_City[city]` | `fact_store_night_grid[city]` | `1 : *` | Single (`Dim → Fact`) | Conformed city slicer for store-night fixed cost |
| `fact_orders[order_id]` | `fact_refunds[order_id]` | `1 : 1` (0..1) | **Both** *(required by Power BI for 1:1)* | **Zero double-counting; `fact_refunds` is a leaf table so refunds still follow original order's date/hour/city!** |

*(Do **NOT** add a separate `Dim_Date → fact_refunds` or `Dim_Hour → fact_refunds` relationship — that would misattribute refunds to their processing timestamp instead of the original order!)*

---

## 4. Theme & Design Standards

1. Go to **View → Themes → Browse for themes** and load **[zippto_cfo_theme.json](zippto_cfo_theme.json)**.
2. Palette: Dark Navy (`#0F1E3A`), Royal Blue (`#1E40AF`), Light Grey canvas (`#F3F4F6`), White cards (`#FFFFFF`), Profit Green (`#15803D`), Loss Red (`#B91C1C`), Experiment Accent Amber (`#D97706`).
3. Canvas size: **16:9 (`1280 × 720 px`)** with a clean top navy header bar (title + period subtitle + page slicers on right/top).
4. **Slicer placement (synced across Pages 1–4 where applicable via *View → Sync Slicers*):**
   - `Dim_City[city]` (Dropdown multi-select)
   - `Dim_Date[Week_Label]` / `Dim_Date[Period_Label]` (Default filter: **`Is_Since_Launch = TRUE`**, Weeks 9–16)
   - `Dim_Hour[hour_band]` (`Day` / `Night`) — *disable on visuals that explicitly compare Day vs Night*
   - `Dim_Customers[experiment_group]` (`control` / `free_delivery`) — *highlight disclaimer on Page 3 that fixed store cost is descriptive only when sliced by experiment group*
   - **Order Status:** Because `fact_orders` contains delivered orders only (`DELIVERED`, non-test, per M1), display a subtle static caption: *"Scope: Delivered, non-test, deduplicated orders; refunds linked 1:1 via `order_id`."* (Do not fabricate cancelled rows into `fact_orders`.)

---

## 5. Page-by-Page Build Blueprint

### Page 1 — Executive Overview
- **Top KPI Card Row (7 cards, Since Launch default):**
  1. `[Total Delivered Orders]` → **`173,726`** *(316,981 if All 16 Weeks)*
  2. `[Total GMV (INR)]` → **`₹97.00M`**
  3. `[AOV (INR)]` → **`₹558.37`**
  4. `[Full CM Pre-Refund (INR)]` → **`₹13.40M`** *(conditional font via `[CM Color]`)*
  5. `[Night Order Share %]` → **`16.89%`**
  6. `[Night Repeat Rate %]` → **`85.72%`**
  7. `[On-Time Delivery %]` (filtered `Night`) → **`80.31%`** *(add tooltip for Day `66.58%`)*
- **Visuals (2×2 grid):**
  - *Top Left:* Clustered Bar — **Day vs Night Delivered Orders** (`Dim_Hour[hour_band]` vs `[Total Delivered Orders]`).
  - *Top Right:* Clustered Column — **Day vs Night Contribution Margin / Order (₹)** (`[Full CM per Order (INR)]`, `[Full CM per Order Refund-Adj (INR)]`, conditional color `< 0` red).
  - *Bottom Left:* Horizontal Bar — **City-wise Night Profitability** (visual filter `Night`, `Dim_City[city]` vs `[Full CM per Order (INR)]`, drill-down to `Dim_Stores[store_id]`).
  - *Bottom Right:* Line Chart — **Weekly Night-Order Trend** (`Dim_Date[Week_Label]`, W9–W16 vs `[Night Orders]`).

### Page 2 — Night Unit Economics *(Page filter: `Dim_Hour[hour_band] = "Night"` except Hourly chart)*
- **Top KPI Strip:** `[Night Orders]` (`29,343`), `[Net Revenue per Order (INR)]` (`₹113.71`), `[Allocated Night Store Cost (Hour-Safe, INR)]` (`₹2,060,800`), `[Full CM per Order (INR)]` (`−₹21.52`), `[Full CM per Order Refund-Adj (INR)]` (`−₹24.36`), `[Refund Rate %]` (`2.72%`).
- **Visuals:**
  - *Top Left:* Combo Chart — **Hourly Contribution Margin (₹/order) & Volume** (`Dim_Hour[hour]` `0–23`, turn off page-level Night filter for this visual so Night vs Day contrast pops!).
  - *Top Right:* Stacked Bar — **Night Cost Breakdown** (`Rider ₹1.70M` · `Packaging ₹0.21M` · `Fixed Night Store ₹2.06M`).
  - *Middle Left:* Bar Chart — **City-wise Night CM / Order (Official vs Refund-Adj.)** highlighting negative bars in red.
  - *Bottom Full Width:* Conditional-Formatted Table — **Store-Night Profitability (`16` Night-Enabled Stores)** (`store_id`, `city`, `orders`, `zero_order_nights`, `store_cost/order`, `CM/order Pre-Refund`, `CM/order Refund-Adj.`), with drill-through to daily rows in `fact_store_night_grid`.

### Page 3 — Experiment Analysis *(Free Delivery vs Control)*
- **Banner Callout (required governance note):** *"Causal Metric = Variable CM / Assigned User (excludes shared ₹2.06M fixed store cost). Allocated fixed store costs are descriptive reconciliation only. Overall ITT lift = +14.85% (p=1.20e−10); W16 observed = −0.03% (approx 95% CI [−7.50%, +7.44%])."*
- **Top KPI Cards (grouped by `experiment_group`):** `[Assigned Customers]` (`21,098` / `20,902`), `[Night Conversion Rate %]` (`21.53%` / `21.18%`), `[Night Orders per Assigned Customer]` (`0.7467` / `0.6501`), `[AOV (INR)]` (`₹475.54` / `₹474.54`), `[Variable CM per Assigned Customer (INR)]` (`₹27.82` / `₹40.30`), `[Refund Rate %]` (`2.70%` / `2.73%`).
- **Visuals:**
  - *Left:* Line Chart — **Weekly Treatment Lift % (`[Orders Lift vs Control %]`, W9–W16)** showing novelty decay slope `−4.26 pp/week`.
  - *Right:* Clustered Column — **Weekly Variable CM / Assigned Customer (`free_delivery` vs `control`)**.
  - *Bottom Left:* Compact Table — `Ref_Experiment_Tests` (exact SciPy 95% CIs, p-values, estimands).
  - *Bottom Right:* Compact Table — `Ref_Experiment_Balance` (SRM `p = 0.3389`, city `p = 0.4925`, pre-launch checks).

### Page 4 — City & Customer Insights
- **Visuals (2×3 grid):**
  - *City Order Volume* (Bar, Day vs Night stacked).
  - *City Net GMV (₹)* (Bar, ranked descending: BLR → MUM → GUR → HYD).
  - *City Contribution Margin (`₹` Total & `₹/order`)* (Combo / Table with red/green icons).
  - *Refund Rate % by City* (Night vs Day clustered bar).
  - *Night Repeat Customers* (`[Active Night Customers]` vs `[Night Repeat Customers]` funnel/bars + `[Night Repeat Rate %]` card).
  - *Night vs Day Customer Activity Matrix* (City × Hour Band with `[Active Night Customers]`, `[Total Delivered Orders]`, `[AOV (INR)]`).

---

## 6. Post-Build Validation Checklist (Verify Inside Power BI Desktop)

- [ ] `Total Delivered Orders` (All 16 Weeks) = **`316,981`** (matches M1 & M3 Q1).
- [ ] `Net GMV (INR)` (Since Launch) = **`₹95,121,024.41`** (matches M2 & M3 Q2).
- [ ] `Night Order Share %` (Since Launch) = **`16.89%`** (matches M3 Q3).
- [ ] `AOV (INR)` (Since Launch) = Night **`₹475.08`** / Day **`₹575.30`** (matches M2 & M3 Q4).
- [ ] `On-Time Delivery %` = Night **`80.31%`** / Day **`66.58%`** (matches M3 Q5).
- [ ] `Full CM per Order (INR)` = Night **`−₹21.52`** / Day **`+₹97.17`** (matches M2 & M3 Q6).
- [ ] `Fixed Night Store Cost (INR)` = **`₹2,060,800.00`** across all 16 stores × 56 nights (matches M2).
- [ ] `Night Repeat Rate %` = **`85.72%`** (`7,687 / 8,968`, matches M3 Q8).
- [ ] `Refund Rate %` = Night **`2.72%`** / Day **`1.81%`** (matches M2 & M3 Q9).
- [ ] `Assigned Customers` = **`42,000`** (`21,098` / `20,902`), `Night Orders` = **`29,343`** (`15,754` / `13,589`, matches M3 Q12 & M4).
- [ ] Save final file as **`dashboard/Zippto_Night_Owl_Dashboard.pbix`**.
