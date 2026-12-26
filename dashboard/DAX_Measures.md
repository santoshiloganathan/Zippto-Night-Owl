# DAX Measures — Zippto Night Owl Power BI Dashboard

> Create a dedicated empty table named **`_Measures`** (*Home → Enter Data → name it `_Measures`*) and place every measure below inside it using organized Display Folders.  
> **Validation rule:** Benchmark values listed beside measures assume **Since Launch (`is_since_launch = TRUE`, Weeks 9–16, `2026-09-28` to `2026-11-22 IST`)** unless noted otherwise.

---

## 0. Dimension Table: `Dim_Date` (Calculated Table)

```dax
Dim_Date =
VAR BaseCal = CALENDAR(DATE(2026, 8, 3), DATE(2026, 11, 22))
RETURN
ADDCOLUMNS(
    BaseCal,
    "Date_Key", [Date],
    "Week_Num", INT(DATEDIFF(DATE(2026, 8, 3), [Date], DAY) / 7) + 1,
    "Week_Label", "W" & FORMAT(INT(DATEDIFF(DATE(2026, 8, 3), [Date], DAY) / 7) + 1, "00"),
    "Is_Since_Launch", [Date] >= DATE(2026, 9, 28),
    "Period_Label", IF([Date] >= DATE(2026, 9, 28), "Since Launch (W9–W16)", "Pre-Launch (W1–W8)"),
    "Day_Of_Week", FORMAT([Date], "ddd"),
    "Month_Name", FORMAT([Date], "mmm yyyy")
)
```

*(Mark `Dim_Date` as Date Table on `[Date]`. `112` rows exact: `2026-08-03` to `2026-11-22`.)*

---

## 1. Display Folder: `01_Orders_and_Volume`

```dax
// All delivered orders under current filter context
// Benchmark (All 16 wks): 316,981 | Since Launch: 173,726 | Night: 29,343 | Day: 144,383
Total Delivered Orders =
COUNTROWS(fact_orders)
```
Format: `#,##0`

```dax
// Night delivered orders (00:00–03:59 IST)
// Benchmark (Since Launch): 29,343
Night Orders =
CALCULATE(
    [Total Delivered Orders],
    Dim_Hour[hour_band] = "Night"
)
```
Format: `#,##0`

```dax
// Day delivered orders (04:00–23:59 IST)
// Benchmark (Since Launch): 144,383
Day Orders =
CALCULATE(
    [Total Delivered Orders],
    Dim_Hour[hour_band] = "Day"
)
```
Format: `#,##0`

```dax
// Night Order Share (%) — ignores Hour Band slicer so numerator/denominator stay coherent
// Benchmark (Since Launch): 16.89%
Night Order Share % =
DIVIDE(
    CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Night"),
    CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour)),
    0
)
```
Format: `0.00%`

```dax
// On-Time Delivery % (delivered_minutes <= promised_minutes)
// Benchmark (Since Launch): Night 80.31% | Day 66.58%
On-Time Orders =
CALCULATE(
    COUNTROWS(fact_orders),
    fact_orders[delivered_minutes] <= fact_orders[promised_minutes]
)

On-Time Delivery % =
DIVIDE([On-Time Orders], [Total Delivered Orders], 0)
```
Format: `0.00%`

```dax
// Avg Promised vs Delivered Minutes
Avg Promised Min = AVERAGE(fact_orders[promised_minutes])
Avg Delivered Min = AVERAGE(fact_orders[delivered_minutes])
```
Format: `0.00`

---

## 2. Display Folder: `02_Revenue_and_Refunds`

```dax
// Gross Merchandise Value (INR)
// Benchmark (Since Launch): ₹97,003,805.44 | Night: ₹13,940,154.26 | Day: ₹83,063,651.18
Total GMV (INR) =
SUM(fact_orders[gmv])
```
Format: `₹#,##0.00`

```dax
// Average Order Value (INR)
// Benchmark (Since Launch): Night ₹475.08 | Day ₹575.30 | Total ₹558.37
AOV (INR) =
DIVIDE([Total GMV (INR)], [Total Delivered Orders], 0)
```
Format: `₹#,##0.00`

```dax
// Refunds linked 1:1 on original order_id — NEVER double-counted!
// Benchmark (Since Launch): 5,677 refunds | ₹1,882,781.03
Refund Count =
COUNTROWS(fact_refunds)

Refund GMV Abs (INR) =
CALCULATE(SUMX(fact_refunds, ABS(fact_refunds[gmv])))
```
Format: `₹#,##0.00`

```dax
// Net GMV = Gross GMV - |Refund GMV|
// Benchmark (Since Launch): ₹95,121,024.41 (BLR ₹32.12M, MUM ₹29.16M, GUR ₹17.02M, HYD ₹16.82M)
Net GMV (INR) =
[Total GMV (INR)] - [Refund GMV Abs (INR)]
```
Format: `₹#,##0.00`

```dax
// Refund Rate (% of GMV)
// Benchmark (Since Launch): Night 2.72% | Day 1.81% | Total 1.94%
Refund Rate % =
DIVIDE([Refund GMV Abs (INR)], [Total GMV (INR)], 0)
```
Format: `0.00%`

```dax
// Discounts, Delivery Fees & Official Net Revenue = 22% * (GMV - Discount) + Delivery Fee
// Benchmark (Since Launch): Net Revenue ₹23,403,846.33 (Night ₹3,336,581.57 | Day ₹20,067,264.76)
Total Discounts (INR) = SUM(fact_orders[discount])
Total Delivery Fee (INR) = SUM(fact_orders[delivery_fee])

Net Revenue (INR) =
SUMX(
    fact_orders,
    0.22 * (fact_orders[gmv] - fact_orders[discount]) + fact_orders[delivery_fee]
)

Net Revenue per Order (INR) =
DIVIDE([Net Revenue (INR)], [Total Delivered Orders], 0)
```
Format: `₹#,##0.00`

---

## 3. Display Folder: `03_Unit_Economics_and_Costs`

```dax
// Variable Rider Cost (from Dim_Hour 1:* lookup; exact cost_rider_by_hour.csv values)
// Benchmark (Since Launch): Night ₹1,701,894 | Day ₹5,026,270 | Total ₹6,728,164
Rider Cost (INR) =
SUMX(
    fact_orders,
    RELATED(Dim_Hour[rider_cost_per_order])
)

// Packaging Cost (₹7.00 per delivered order)
// Benchmark (Since Launch): Night ₹205,401 | Day ₹1,010,681 | Total ₹1,216,082
Packaging Cost (INR) =
[Total Delivered Orders] * 7.0
```
Format: `₹#,##0.00`

```dax
// Variable Contribution Margin (EXCLUDING fixed night store cost — CAUSAL LENS!)
// Benchmark (Since Launch): Night ₹1,429,286.57 (₹48.71/ord)
//   free_delivery: ₹37.26/ord (₹27.82/user) | control: ₹61.99/ord (₹40.30/user)
Variable CM Pre-Refund (INR) =
[Net Revenue (INR)] - [Rider Cost (INR)] - [Packaging Cost (INR)]

Variable CM per Order (INR) =
DIVIDE([Variable CM Pre-Refund (INR)], [Total Delivered Orders], 0)

// Refund-adjusted Variable CM (22% gross margin on refunded GMV)
Refund Margin Adj 22% (INR) =
[Refund GMV Abs (INR)] * 0.22

Variable CM Refund-Adj (INR) =
[Variable CM Pre-Refund (INR)] - [Refund Margin Adj 22% (INR)]
```
Format: `₹#,##0.00`

```dax
// Fixed Night Store Cost from complete 896-row store_night_grid (includes zero-order nights!)
// IMPORTANT: Applies ONLY when Hour Band includes Night and date >= 2026-09-28.
// Benchmark (Since Launch): ₹2,060,800.00 (16 stores × 56 nights × ₹2,300; 0 zero-order nights)
Fixed Night Store Cost (INR) =
IF(
    ISCROSSFILTERED(Dim_Hour[hour_band]) && SELECTEDVALUE(Dim_Hour[hour_band]) = "Day",
    0,
    IF(
        HASONEVALUE(Dim_Customers[experiment_group]),
        // Descriptive order-share allocation when sliced by Experiment Group
        VAR NightOrdTotal = CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Customers[experiment_group]), Dim_Hour[hour_band] = "Night")
        VAR NightOrdGrp   = CALCULATE([Total Delivered Orders], Dim_Hour[hour_band] = "Night")
        VAR GridFixed     = SUM(fact_store_night_grid[fixed_store_cost_inr])
        RETURN DIVIDE(NightOrdGrp, NightOrdTotal, 0) * GridFixed,
        // Exact store-night fixed cost when NOT sliced by Experiment Group
        SUM(fact_store_night_grid[fixed_store_cost_inr])
    )
)
```
Format: `₹#,##0.00`

> **Slicer-safety note for `Fixed Night Store Cost (INR)`:** When sliced by `Dim_Hour[hour]` individually (`0, 1, 2, 3`), use store-night order-share weighting to avoid assigning the full ₹2,300/store-night to each individual hour! Use this **Hour-Safe** version for Page 2's hourly chart:

```dax
// Safe for Hourly (0–23), Day/Night, City, Store, Date, and Week slicers
Allocated Night Store Cost (Hour-Safe, INR) =
VAR GridDates = VALUES(Dim_Date[Date])
VAR IsNightHour = SELECTEDVALUE(Dim_Hour[hour_ist], -1) IN {0, 1, 2, 3}
RETURN
IF(
    NOT ISFILTERED(Dim_Hour[hour_ist]),
    [Fixed Night Store Cost (INR)],
    IF(
        IsNightHour,
        SUMX(
            VALUES(fact_store_night_grid[store_id]),
            VAR StoreN = CALCULATE(SUM(fact_store_night_grid[delivered_orders]), GridDates)
            VAR StoreF = CALCULATE(SUM(fact_store_night_grid[fixed_store_cost_inr]), GridDates)
            VAR HrOrd  = CALCULATE([Total Delivered Orders], Dim_Hour[hour_band] = "Night")
            RETURN DIVIDE(HrOrd, StoreN, 0) * StoreF
        ),
        0
    )
)
```

```dax
// Full Contribution Margin (Official M2 Pre-Refund & Refund-Adjusted 22%)
// Benchmark (Since Launch):
//   Night Pre-Refund: -₹631,513.43 (-₹21.52/ord) | Refund-Adj: -₹714,893.05 (-₹24.36/ord)
//   Day   Pre-Refund: +₹14,030,313.76 (+₹97.17/ord) | Refund-Adj: +₹13,699,481.55 (+₹94.88/ord)
Full CM Pre-Refund (INR) =
[Variable CM Pre-Refund (INR)] - [Allocated Night Store Cost (Hour-Safe, INR)]

Full CM per Order (INR) =
DIVIDE([Full CM Pre-Refund (INR)], [Total Delivered Orders], 0)

Full CM Refund-Adj (INR) =
[Variable CM Refund-Adj (INR)] - [Allocated Night Store Cost (Hour-Safe, INR)]

Full CM per Order Refund-Adj (INR) =
DIVIDE([Full CM Refund-Adj (INR)], [Total Delivered Orders], 0)

// Full-Refund-Loss Sensitivity (100% GMV unrecovered)
Full CM Sensitivity 100% Refund (INR) =
[Full CM Pre-Refund (INR)] - [Refund GMV Abs (INR)]
```
Format: `₹#,##0.00;−₹#,##0.00;₹0.00`

```dax
// Conditional formatting helper (Green >= 0, Red < 0)
CM Color =
IF([Full CM per Order (INR)] >= 0, "#15803D", "#B91C1C")
```

---

## 4. Display Folder: `04_Customers_and_Experiment`

```dax
// Assigned Customers — ALWAYS uses Dim_Customers (includes ZERO-order customers!)
// Benchmark: Total 42,000 | free_delivery 21,098 | control 20,902
Assigned Customers =
COUNTROWS(Dim_Customers)
```
Format: `#,##0`

```dax
// Active Night Customers (>= 1 night order under current filter context)
// Benchmark (Since Launch): Total 8,968 | free_delivery 4,542 | control 4,426
Active Night Customers =
CALCULATE(
    DISTINCTCOUNT(fact_orders[customer_id]),
    Dim_Hour[hour_band] = "Night"
)

// Night Repeat Customers (2+ night orders under current filter context)
// Benchmark (Since Launch): Total 7,687 | free_delivery 4,002 | control 3,685
Night Repeat Customers =
COUNTROWS(
    FILTER(
        VALUES(Dim_Customers[customer_id]),
        CALCULATE([Total Delivered Orders], Dim_Hour[hour_band] = "Night") >= 2
    )
)

// Night Repeat Rate (%)
// Benchmark (Since Launch): 85.72% (7,687 / 8,968)
Night Repeat Rate % =
DIVIDE([Night Repeat Customers], [Active Night Customers], 0)
```
Format: `0.00%`

```dax
// Night Conversion Rate (% of assigned customers with >= 1 night order)
// Benchmark (Since Launch): free_delivery 21.53% | control 21.18%
Night Conversion Rate % =
DIVIDE([Active Night Customers], [Assigned Customers], 0)
```
Format: `0.00%`

```dax
// Primary ITT Metric: Night Orders per Assigned Customer
// Benchmark (Since Launch): free_delivery 0.7467 | control 0.6501 (+14.85%)
Night Orders per Assigned Customer =
DIVIDE([Night Orders], [Assigned Customers], 0)
```
Format: `0.0000`

```dax
// Causal Variable CM per Assigned Customer (Pre-Refund & Refund-Adj. 22%)
// Benchmark (Since Launch):
//   Pre-Refund: free_delivery ₹27.82 | control ₹40.30 (diff -₹12.48)
//   Refund-Adj: free_delivery ₹25.71 | control ₹38.44 (diff -₹12.73)
Variable CM per Assigned Customer (INR) =
DIVIDE(
    CALCULATE([Variable CM Pre-Refund (INR)], Dim_Hour[hour_band] = "Night"),
    [Assigned Customers],
    0
)

Variable CM RefAdj per Assigned Customer (INR) =
DIVIDE(
    CALCULATE([Variable CM Refund-Adj (INR)], Dim_Hour[hour_band] = "Night"),
    [Assigned Customers],
    0
)

// Weekly Treatment Lift (%) on Night Orders per Assigned Customer
Orders Lift vs Control % =
VAR TrtRate = CALCULATE([Night Orders per Assigned Customer], Dim_Customers[experiment_group] = "free_delivery")
VAR CtlRate = CALCULATE([Night Orders per Assigned Customer], Dim_Customers[experiment_group] = "control")
RETURN DIVIDE(TrtRate, CtlRate, 1) - 1
```
Format: `+0.00%;−0.00%;0.00%`
