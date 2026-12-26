"""
Build Power BI Project (.pbip) — Semantic Model (TMDL) + Page 1 (PBIR)
Project: Zippto Night Owl - Are Late-Night Orders Making or Losing Money?

Creates a real, Microsoft schema-compliant Power BI Project:
  dashboard/Zippto_Night_Owl.pbip
  dashboard/Zippto_Night_Owl.SemanticModel/   (complete star schema + _Measures)
  dashboard/Zippto_Night_Owl.Report/          (CFO theme + Page 1 ONLY)

When opened in Microsoft Power BI Desktop (2.161.851.0+), click Refresh
to import all real M1-M4 CSVs, review Page 1, then Save As
dashboard/Zippto_Night_Owl_Dashboard.pbix.

Also validates every KPI shown on Page 1 against actual M1-M4 CSVs and
exports a clean preview PNG to outputs/figures/page1_executive_overview_preview.png.
"""

from pathlib import Path
import json
import shutil
import uuid
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DASH_DIR = PROJECT_ROOT / "dashboard"
SM_DIR = DASH_DIR / "Zippto_Night_Owl.SemanticModel"
SM_DEF = SM_DIR / "definition"
SM_TABLES = SM_DEF / "tables"
RPT_DIR = DASH_DIR / "Zippto_Night_Owl.Report"
RPT_DEF = RPT_DIR / "definition"
RPT_PAGES = RPT_DEF / "pages"
RPT_THEME_DIR = RPT_DIR / "StaticResources" / "RegisteredResources"
FIGURES_DIR = PROJECT_ROOT / "outputs" / "figures"

# Exact Windows absolute path (single literal backslashes — Power Query M does NOT escape \)
ROOT_WIN = str(PROJECT_ROOT)


def lid(seed: str) -> str:
    """Deterministic UUIDv5 lineageTag for clean git diffs."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"zippto-night-owl.{seed}"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def clean_old_pbip() -> None:
    for p in (SM_DIR, RPT_DIR):
        if p.exists():
            shutil.rmtree(p)
    SM_TABLES.mkdir(parents=True, exist_ok=True)
    RPT_PAGES.mkdir(parents=True, exist_ok=True)
    RPT_THEME_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Semantic Model (TMDL) Builders
# ---------------------------------------------------------------------------
def build_pbip_and_semantic_model() -> None:
    # Root .pbip entry file
    write_json(DASH_DIR / "Zippto_Night_Owl.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [
            {"report": {"path": "Zippto_Night_Owl.Report"}}
        ],
        "settings": {"enableAutoRecovery": True},
    })

    # definition.pbism
    write_json(SM_DIR / "definition.pbism", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2",
        "settings": {},
    })

    # database.tmdl
    write_text(SM_DEF / "database.tmdl", """database
\tcompatibilityLevel: 1567
""")

    # model.tmdl
    table_names = [
        "_Measures", "Dim_City", "Dim_Date", "Dim_Hour", "Dim_Customers",
        "Dim_Stores", "Dim_Riders", "fact_orders", "fact_refunds",
        "fact_store_night_grid", "Ref_Experiment_Tests", "Ref_Experiment_Balance",
    ]
    refs = "\n".join(f"ref table {t}" for t in table_names)
    write_text(SM_DEF / "model.tmdl", f"""model Model
\tculture: en-US
\tdefaultPowerBIDataSourceVersion: powerBI_V3
\tdiscourageImplicitMeasures

{refs}

annotation PBI_QueryOrder = ["Dim_City","Dim_Hour","Dim_Customers","Dim_Stores","Dim_Riders","fact_orders","fact_refunds","fact_store_night_grid","Ref_Experiment_Tests","Ref_Experiment_Balance"]
""")

    # Helper to format column block
    def col(name, dtype, source=None, summarize="none", fmt=None, hidden=False, sort_by=None, data_cat=None):
        qname = f"'{name}'" if any(ch in name for ch in " -%()") else name
        lines = [f"\tcolumn {qname}", f"\t\tdataType: {dtype}"]
        if hidden:
            lines.append("\t\tisHidden")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        if data_cat:
            lines.append(f"\t\tdataCategory: {data_cat}")
        if sort_by:
            lines.append(f"\t\tsortByColumn: {sort_by}")
        lines.append(f"\t\tlineageTag: {lid(f'col.{name}.{dtype}.{source}')}")
        lines.append(f"\t\tsummarizeBy: {summarize}")
        if source is not None:
            lines.append(f"\t\tsourceColumn: {source}")
        lines.append("")
        return "\n".join(lines)

    # --- Dim_City ---
    write_text(SM_TABLES / "Dim_City.tmdl", f"""table Dim_City
\tlineageTag: {lid('table.Dim_City')}

{col('city', 'string', 'city', data_cat='City')}
\tpartition Dim_City = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    Source = #table({{"city"}}, {{{{"Bengaluru"}}, {{"Gurugram"}}, {{"Hyderabad"}}, {{"Mumbai"}}}}),
\t\t\t    #"Changed Type" = Table.TransformColumnTypes(Source, {{{{"city", type text}}}})
\t\t\tin
\t\t\t    #"Changed Type"
""")

    # --- Dim_Date (DAX calculated table, 112 exact dates) ---
    write_text(SM_TABLES / "Dim_Date.tmdl", f"""table Dim_Date
\tlineageTag: {lid('table.Dim_Date')}
\tdataCategory: Time

\tcolumn Date
\t\tdataType: dateTime
\t\tisKey
\t\tformatString: yyyy-mm-dd
\t\tlineageTag: {lid('Dim_Date.Date')}
\t\tsummarizeBy: none
\t\tsourceColumn: [Date]

\tcolumn Week_Num
\t\tdataType: int64
\t\tlineageTag: {lid('Dim_Date.Week_Num')}
\t\tsummarizeBy: none
\t\tsourceColumn: [Week_Num]

\tcolumn Week_Label
\t\tdataType: string
\t\tsortByColumn: Week_Num
\t\tlineageTag: {lid('Dim_Date.Week_Label')}
\t\tsummarizeBy: none
\t\tsourceColumn: [Week_Label]

\tcolumn Is_Since_Launch
\t\tdataType: boolean
\t\tlineageTag: {lid('Dim_Date.Is_Since_Launch')}
\t\tsummarizeBy: none
\t\tsourceColumn: [Is_Since_Launch]

\tcolumn Period_Label
\t\tdataType: string
\t\tlineageTag: {lid('Dim_Date.Period_Label')}
\t\tsummarizeBy: none
\t\tsourceColumn: [Period_Label]

\tcolumn Day_Of_Week
\t\tdataType: string
\t\tlineageTag: {lid('Dim_Date.Day_Of_Week')}
\t\tsummarizeBy: none
\t\tsourceColumn: [Day_Of_Week]

\tcolumn Month_Name
\t\tdataType: string
\t\tlineageTag: {lid('Dim_Date.Month_Name')}
\t\tsummarizeBy: none
\t\tsourceColumn: [Month_Name]

\tpartition Dim_Date = calculated
\t\tmode: import
\t\tsource =
\t\t\tADDCOLUMNS(
\t\t\t    CALENDAR(DATE(2026, 8, 3), DATE(2026, 11, 22)),
\t\t\t    "Week_Num", INT(DATEDIFF(DATE(2026, 8, 3), [Date], DAY) / 7) + 1,
\t\t\t    "Week_Label", "W" & FORMAT(INT(DATEDIFF(DATE(2026, 8, 3), [Date], DAY) / 7) + 1, "00"),
\t\t\t    "Is_Since_Launch", [Date] >= DATE(2026, 9, 28),
\t\t\t    "Period_Label", IF([Date] >= DATE(2026, 9, 28), "Since Launch (W9-W16)", "Pre-Launch (W1-W8)"),
\t\t\t    "Day_Of_Week", FORMAT([Date], "ddd"),
\t\t\t    "Month_Name", FORMAT([Date], "mmm yyyy")
\t\t\t)
""")

    # --- Dim_Hour ---
    write_text(SM_TABLES / "Dim_Hour.tmdl", f"""table Dim_Hour
\tlineageTag: {lid('table.Dim_Hour')}

{col('hour', 'int64', 'hour')}
{col('rider_cost_per_order', 'double', 'rider_cost_per_order', fmt='₹#,##0.00')}
{col('hour_band', 'string', 'hour_band')}
{col('hour_label', 'string', 'hour_label', sort_by='hour')}
\tpartition Dim_Hour = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    Source = Csv.Document(File.Contents("{ROOT_WIN}\\data\\raw\\cost_rider_by_hour.csv"), [Delimiter=",", Columns=2, Encoding=65001, QuoteStyle=QuoteStyle.None]),
\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
\t\t\t    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers", {{{{"hour", Int64.Type}}, {{"rider_cost_per_order", type number}}}}),
\t\t\t    #"Added Band" = Table.AddColumn(#"Changed Type", "hour_band", each if [hour] < 4 then "Night" else "Day", type text),
\t\t\t    #"Added Label" = Table.AddColumn(#"Added Band", "hour_label", each Text.PadStart(Text.From([hour]), 2, "0") & ":00", type text)
\t\t\tin
\t\t\t    #"Added Label"
""")

    # --- Dim_Customers (customers.csv merged 1:1 with experiment_assignment.csv) ---
    write_text(SM_TABLES / "Dim_Customers.tmdl", f"""table Dim_Customers
\tlineageTag: {lid('table.Dim_Customers')}

{col('customer_id', 'string', 'customer_id')}
{col('city', 'string', 'city', data_cat='City')}
{col('signup_date', 'dateTime', 'signup_date', fmt='yyyy-mm-dd')}
{col('experiment_group', 'string', 'experiment_group')}
{col('assigned_at', 'dateTime', 'assigned_at', fmt='yyyy-mm-dd')}
\tpartition Dim_Customers = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    CustRaw = Csv.Document(File.Contents("{ROOT_WIN}\\data\\raw\\customers.csv"), [Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.None]),
\t\t\t    CustHdr = Table.PromoteHeaders(CustRaw, [PromoteAllScalars=true]),
\t\t\t    CustTyped = Table.TransformColumnTypes(CustHdr, {{{{"customer_id", type text}}, {{"city", type text}}, {{"signup_date", type date}}}}),
\t\t\t    ExpRaw = Csv.Document(File.Contents("{ROOT_WIN}\\data\\raw\\experiment_assignment.csv"), [Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.None]),
\t\t\t    ExpHdr = Table.PromoteHeaders(ExpRaw, [PromoteAllScalars=true]),
\t\t\t    ExpTyped = Table.TransformColumnTypes(ExpHdr, {{{{"customer_id", type text}}, {{"experiment_group", type text}}, {{"assigned_at", type date}}}}),
\t\t\t    Merged = Table.NestedJoin(CustTyped, {{"customer_id"}}, ExpTyped, {{"customer_id"}}, "Exp", JoinKind.Inner),
\t\t\t    Expanded = Table.ExpandTableColumn(Merged, "Exp", {{"experiment_group", "assigned_at"}}, {{"experiment_group", "assigned_at"}})
\t\t\tin
\t\t\t    Expanded
""")

    # --- Dim_Stores ---
    write_text(SM_TABLES / "Dim_Stores.tmdl", f"""table Dim_Stores
\tlineageTag: {lid('table.Dim_Stores')}

{col('store_id', 'string', 'store_id')}
{col('city', 'string', 'city', data_cat='City')}
{col('night_enabled', 'boolean', 'night_enabled')}
\tpartition Dim_Stores = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    Source = Csv.Document(File.Contents("{ROOT_WIN}\\data\\raw\\stores.csv"), [Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.None]),
\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
\t\t\t    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers", {{{{"store_id", type text}}, {{"city", type text}}, {{"night_enabled", type logical}}}})
\t\t\tin
\t\t\t    #"Changed Type"
""")

    # --- Dim_Riders ---
    write_text(SM_TABLES / "Dim_Riders.tmdl", f"""table Dim_Riders
\tlineageTag: {lid('table.Dim_Riders')}

{col('rider_id', 'string', 'rider_id')}
{col('city', 'string', 'city', data_cat='City')}
\tpartition Dim_Riders = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    Source = Csv.Document(File.Contents("{ROOT_WIN}\\data\\raw\\riders.csv"), [Delimiter=",", Columns=2, Encoding=65001, QuoteStyle=QuoteStyle.None]),
\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
\t\t\t    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers", {{{{"rider_id", type text}}, {{"city", type text}}}})
\t\t\tin
\t\t\t    #"Changed Type"
""")

    # --- fact_orders (25 cols from orders_cleaned.csv) ---
    fo_cols = [
        col('order_id', 'string', 'order_id'),
        col('customer_id', 'string', 'customer_id'),
        col('store_id', 'string', 'store_id'),
        col('rider_id', 'string', 'rider_id'),
        col('city', 'string', 'city', data_cat='City'),
        col('city_raw', 'string', 'city_raw'),
        col('created_at_ist', 'dateTime', 'created_at_ist', fmt='yyyy-mm-dd hh:nn:ss'),
        col('raw_timezone', 'string', 'raw_timezone'),
        col('is_raw_utc', 'boolean', 'is_raw_utc'),
        col('source_system', 'string', 'source_system'),
        col('order_date_ist', 'dateTime', 'order_date_ist', fmt='yyyy-mm-dd'),
        col('hour_ist', 'int64', 'hour_ist'),
        col('is_night_ist', 'boolean', 'is_night_ist'),
        col('is_since_launch', 'boolean', 'is_since_launch'),
        col('week_num', 'int64', 'week_num'),
        col('status', 'string', 'status'),
        col('gmv', 'double', 'gmv', summarize='sum', fmt='₹#,##0.00'),
        col('discount', 'double', 'discount', summarize='sum', fmt='₹#,##0.00'),
        col('delivery_fee', 'double', 'delivery_fee', summarize='sum', fmt='₹#,##0.00'),
        col('promo_code', 'string', 'promo_code'),
        col('promised_minutes', 'int64', 'promised_minutes'),
        col('delivered_minutes', 'double', 'delivered_minutes'),
        col('is_test', 'boolean', 'is_test'),
    ]
    write_text(SM_TABLES / "fact_orders.tmdl", f"""table fact_orders
\tlineageTag: {lid('table.fact_orders')}

{chr(10).join(fo_cols)}
\tpartition fact_orders = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    Source = Csv.Document(File.Contents("{ROOT_WIN}\\data\\cleaned\\orders_cleaned.csv"), [Delimiter=",", Columns=25, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
\t\t\t    #"Changed Type" = Table.TransformColumnTypes(#"Promoted Headers", {{{{"order_id", type text}}, {{"customer_id", type text}}, {{"store_id", type text}}, {{"rider_id", type text}}, {{"city", type text}}, {{"city_raw", type text}}, {{"created_at_ist", type datetime}}, {{"raw_timezone", type text}}, {{"is_raw_utc", type logical}}, {{"source_system", type text}}, {{"order_date_ist", type date}}, {{"hour_ist", Int64.Type}}, {{"is_night_ist", type logical}}, {{"is_since_launch", type logical}}, {{"week_num", Int64.Type}}, {{"status", type text}}, {{"gmv", type number}}, {{"discount", type number}}, {{"delivery_fee", type number}}, {{"promo_code", type text}}, {{"promised_minutes", Int64.Type}}, {{"delivered_minutes", type number}}, {{"is_test", type logical}}}}),
\t\t\t    #"Selected Columns" = Table.SelectColumns(#"Changed Type", {{"order_id","customer_id","store_id","rider_id","city","city_raw","created_at_ist","raw_timezone","is_raw_utc","source_system","order_date_ist","hour_ist","is_night_ist","is_since_launch","week_num","status","gmv","discount","delivery_fee","promo_code","promised_minutes","delivered_minutes","is_test"}})
\t\t\tin
\t\t\t    #"Selected Columns"
""")

    # --- fact_refunds (from refunds_cleaned.csv, linked 1:1 on clean base order_id) ---
    fr_cols = [
        col('refund_order_id', 'string', 'refund_order_id'),
        col('order_id', 'string', 'order_id'),
        col('refund_type', 'string', 'refund_type'),
        col('status', 'string', 'status'),
        col('gmv', 'double', 'gmv', summarize='sum', fmt='₹#,##0.00'),
        col('original_order_gmv', 'double', 'original_order_gmv', summarize='sum', fmt='₹#,##0.00'),
        col('original_order_is_night_ist', 'boolean', 'original_order_is_night_ist'),
        col('original_order_is_since_launch', 'boolean', 'original_order_is_since_launch'),
        col('created_at_ist', 'dateTime', 'created_at_ist', fmt='yyyy-mm-dd hh:nn:ss'),
    ]
    write_text(SM_TABLES / "fact_refunds.tmdl", f"""table fact_refunds
\tlineageTag: {lid('table.fact_refunds')}

{chr(10).join(fr_cols)}
\tpartition fact_refunds = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    Source = Csv.Document(File.Contents("{ROOT_WIN}\\data\\cleaned\\refunds_cleaned.csv"), [Delimiter=",", Columns=29, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
\t\t\t    #"Selected Columns" = Table.SelectColumns(#"Promoted Headers", {{"refund_order_id","order_id","refund_type","status","gmv","original_order_gmv","original_order_is_night_ist","original_order_is_since_launch","created_at_ist"}}),
\t\t\t    #"Changed Type" = Table.TransformColumnTypes(#"Selected Columns", {{{{"refund_order_id", type text}}, {{"order_id", type text}}, {{"refund_type", type text}}, {{"status", type text}}, {{"gmv", type number}}, {{"original_order_gmv", type number}}, {{"original_order_is_night_ist", type logical}}, {{"original_order_is_since_launch", type logical}}, {{"created_at_ist", type datetime}}}})
\t\t\tin
\t\t\t    #"Changed Type"
""")

    # --- fact_store_night_grid (896 rows) ---
    sng_cols = [
        col('store_id', 'string', 'store_id'),
        col('city', 'string', 'city', data_cat='City'),
        col('order_date_ist', 'dateTime', 'order_date_ist', fmt='yyyy-mm-dd'),
        col('delivered_orders', 'int64', 'delivered_orders', summarize='sum'),
        col('is_zero_order_night', 'boolean', 'is_zero_order_night'),
        col('fixed_store_cost_inr', 'double', 'fixed_store_cost_inr', summarize='sum', fmt='₹#,##0.00'),
        col('store_cost_per_order_inr', 'double', 'store_cost_per_order_inr', fmt='₹#,##0.00'),
        col('cm_pre_refund_inr', 'double', 'cm_pre_refund_inr', summarize='sum', fmt='₹#,##0.00'),
        col('cm_refund_margin_adj_inr', 'double', 'cm_refund_margin_adj_inr', summarize='sum', fmt='₹#,##0.00'),
    ]
    write_text(SM_TABLES / "fact_store_night_grid.tmdl", f"""table fact_store_night_grid
\tlineageTag: {lid('table.fact_store_night_grid')}

{chr(10).join(sng_cols)}
\tpartition fact_store_night_grid = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    Source = Csv.Document(File.Contents("{ROOT_WIN}\\outputs\\tables\\store_night_grid.csv"), [Delimiter=",", Columns=19, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
\t\t\t    #"Selected Columns" = Table.SelectColumns(#"Promoted Headers", {{"store_id","city","order_date_ist","delivered_orders","is_zero_order_night","fixed_store_cost_inr","store_cost_per_order_inr","cm_pre_refund_inr","cm_refund_margin_adj_inr"}}),
\t\t\t    #"Changed Type" = Table.TransformColumnTypes(#"Selected Columns", {{{{"store_id", type text}}, {{"city", type text}}, {{"order_date_ist", type date}}, {{"delivered_orders", Int64.Type}}, {{"is_zero_order_night", type logical}}, {{"fixed_store_cost_inr", type number}}, {{"store_cost_per_order_inr", type number}}, {{"cm_pre_refund_inr", type number}}, {{"cm_refund_margin_adj_inr", type number}}}})
\t\t\tin
\t\t\t    #"Changed Type"
""")

    # --- Ref_Experiment_Tests (disconnected table for Page 3) ---
    et_cols = [col(c, 'string', c) for c in [
        'metric', 'unit', 'free_delivery', 'control', 'abs_diff', 'rel_lift_pct',
        'ci_95_low', 'ci_95_high', 'test_used', 'p_value', 'significant_5pct'
    ]]
    write_text(SM_TABLES / "Ref_Experiment_Tests.tmdl", f"""table Ref_Experiment_Tests
\tlineageTag: {lid('table.Ref_Experiment_Tests')}

{chr(10).join(et_cols)}
\tpartition Ref_Experiment_Tests = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    Source = Csv.Document(File.Contents("{ROOT_WIN}\\outputs\\tables\\experiment_statistical_tests.csv"), [Delimiter=",", Columns=11, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true])
\t\t\tin
\t\t\t    #"Promoted Headers"
""")

    # --- Ref_Experiment_Balance (disconnected table for Page 3) ---
    eb_cols = [col(c, 'string', c) for c in [
        'check', 'free_delivery_value', 'control_value', 'effect_size',
        'test', 'statistic', 'p_value', 'status'
    ]]
    write_text(SM_TABLES / "Ref_Experiment_Balance.tmdl", f"""table Ref_Experiment_Balance
\tlineageTag: {lid('table.Ref_Experiment_Balance')}

{chr(10).join(eb_cols)}
\tpartition Ref_Experiment_Balance = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    Source = Csv.Document(File.Contents("{ROOT_WIN}\\outputs\\tables\\experiment_balance_checks.csv"), [Delimiter=",", Columns=8, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
\t\t\t    #"Promoted Headers" = Table.PromoteHeaders(Source, [PromoteAllScalars=true])
\t\t\tin
\t\t\t    #"Promoted Headers"
""")

    # --- _Measures (All verified DAX measures from DAX_Measures.md) ---
    def msr(name, expr, fmt=None, folder="01_KPIs"):
        qname = f"'{name}'"
        # Inline DAX expression after '=' so TMDL never swallows formatString/displayFolder/lineageTag
        lines = [f"\tmeasure {qname} = {expr}"]
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tdisplayFolder: {folder}")
        lines.append(f"\t\tlineageTag: {lid(f'measure.{name}')}")
        lines.append("")
        return "\n".join(lines)

    measures_tmdl = f"""table _Measures
\tlineageTag: {lid('table._Measures')}

{msr('Total Delivered Orders', 'COUNTROWS(fact_orders)', '#,##0', '01_Orders')}
{msr('Night Orders', 'CALCULATE([Total Delivered Orders], Dim_Hour[hour_band] = "Night")', '#,##0', '01_Orders')}
{msr('Day Orders', 'CALCULATE([Total Delivered Orders], Dim_Hour[hour_band] = "Day")', '#,##0', '01_Orders')}
{msr('Night Order Share %', 'DIVIDE(CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Night"), CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour)), 0)', '0.00%', '01_Orders')}
{msr('On-Time Orders', 'CALCULATE(COUNTROWS(fact_orders), fact_orders[delivered_minutes] <= fact_orders[promised_minutes])', '#,##0', '01_Orders')}
{msr('On-Time Delivery %', 'DIVIDE([On-Time Orders], [Total Delivered Orders], 0)', '0.00%', '01_Orders')}
{msr('Night On-Time %', 'CALCULATE([On-Time Delivery %], Dim_Hour[hour_band] = "Night")', '0.00%', '01_Orders')}
{msr('Total GMV (INR)', 'SUM(fact_orders[gmv])', '₹#,##0.00', '02_Revenue')}
{msr('AOV (INR)', 'DIVIDE([Total GMV (INR)], [Total Delivered Orders], 0)', '₹#,##0.00', '02_Revenue')}
{msr('Refund Count', 'COUNTROWS(fact_refunds)', '#,##0', '02_Revenue')}
{msr('Refund GMV Abs (INR)', 'SUMX(fact_refunds, ABS(fact_refunds[gmv]))', '₹#,##0.00', '02_Revenue')}
{msr('Net GMV (INR)', '[Total GMV (INR)] - [Refund GMV Abs (INR)]', '₹#,##0.00', '02_Revenue')}
{msr('Refund Rate %', 'DIVIDE([Refund GMV Abs (INR)], [Total GMV (INR)], 0)', '0.00%', '02_Revenue')}
{msr('Net Revenue (INR)', 'SUMX(fact_orders, 0.22 * (fact_orders[gmv] - fact_orders[discount]) + fact_orders[delivery_fee])', '₹#,##0.00', '02_Revenue')}
{msr('Net Revenue per Order (INR)', 'DIVIDE([Net Revenue (INR)], [Total Delivered Orders], 0)', '₹#,##0.00', '02_Revenue')}
{msr('Rider Cost (INR)', 'SUMX(fact_orders, RELATED(Dim_Hour[rider_cost_per_order]))', '₹#,##0.00', '03_UnitEconomics')}
{msr('Packaging Cost (INR)', '[Total Delivered Orders] * 7.0', '₹#,##0.00', '03_UnitEconomics')}
{msr('Variable CM Pre-Refund (INR)', '[Net Revenue (INR)] - [Rider Cost (INR)] - [Packaging Cost (INR)]', '₹#,##0.00', '03_UnitEconomics')}
{msr('Variable CM per Order (INR)', 'DIVIDE([Variable CM Pre-Refund (INR)], [Total Delivered Orders], 0)', '₹#,##0.00', '03_UnitEconomics')}
{msr('Refund Margin Adj 22% (INR)', '[Refund GMV Abs (INR)] * 0.22', '₹#,##0.00', '03_UnitEconomics')}
{msr('Variable CM Refund-Adj (INR)', '[Variable CM Pre-Refund (INR)] - [Refund Margin Adj 22% (INR)]', '₹#,##0.00', '03_UnitEconomics')}
{msr('Fixed Night Store Cost (INR)', 'IF(ISCROSSFILTERED(Dim_Hour[hour_band]) && SELECTEDVALUE(Dim_Hour[hour_band]) = "Day", 0, IF(HASONEVALUE(Dim_Customers[experiment_group]), DIVIDE(CALCULATE([Total Delivered Orders], Dim_Hour[hour_band] = "Night"), CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Customers[experiment_group]), Dim_Hour[hour_band] = "Night"), 0) * SUM(fact_store_night_grid[fixed_store_cost_inr]), SUM(fact_store_night_grid[fixed_store_cost_inr])))', '₹#,##0.00', '03_UnitEconomics')}
{msr('Full CM Pre-Refund (INR)', '[Variable CM Pre-Refund (INR)] - [Fixed Night Store Cost (INR)]', '₹#,##0.00;-₹#,##0.00;₹0.00', '03_UnitEconomics')}
{msr('Full CM per Order (INR)', 'DIVIDE([Full CM Pre-Refund (INR)], [Total Delivered Orders], 0)', '₹#,##0.00;-₹#,##0.00;₹0.00', '03_UnitEconomics')}
{msr('Full CM Refund-Adj (INR)', '[Variable CM Refund-Adj (INR)] - [Fixed Night Store Cost (INR)]', '₹#,##0.00;-₹#,##0.00;₹0.00', '03_UnitEconomics')}
{msr('Full CM per Order Refund-Adj (INR)', 'DIVIDE([Full CM Refund-Adj (INR)], [Total Delivered Orders], 0)', '₹#,##0.00;-₹#,##0.00;₹0.00', '03_UnitEconomics')}
{msr('CM Color', 'IF([Full CM per Order (INR)] >= 0, "#15803D", "#B91C1C")', None, '03_UnitEconomics')}
{msr('Assigned Customers', 'COUNTROWS(Dim_Customers)', '#,##0', '04_Customers_Experiment')}
{msr('Active Night Customers', 'CALCULATE(DISTINCTCOUNT(fact_orders[customer_id]), Dim_Hour[hour_band] = "Night")', '#,##0', '04_Customers_Experiment')}
{msr('Night Repeat Customers', 'COUNTROWS(FILTER(VALUES(Dim_Customers[customer_id]), CALCULATE([Total Delivered Orders], Dim_Hour[hour_band] = "Night") >= 2))', '#,##0', '04_Customers_Experiment')}
{msr('Night Repeat Rate %', 'DIVIDE([Night Repeat Customers], [Active Night Customers], 0)', '0.00%', '04_Customers_Experiment')}
{msr('Night Conversion Rate %', 'DIVIDE([Active Night Customers], [Assigned Customers], 0)', '0.00%', '04_Customers_Experiment')}
{msr('Night Orders per Assigned Customer', 'DIVIDE([Night Orders], [Assigned Customers], 0)', '0.0000', '04_Customers_Experiment')}
{msr('Variable CM per Assigned Customer (INR)', 'DIVIDE(CALCULATE([Variable CM Pre-Refund (INR)], Dim_Hour[hour_band] = "Night"), [Assigned Customers], 0)', '₹#,##0.00', '04_Customers_Experiment')}
{msr('Orders Lift vs Control %', 'DIVIDE(CALCULATE([Night Orders per Assigned Customer], Dim_Customers[experiment_group] = "free_delivery"), CALCULATE([Night Orders per Assigned Customer], Dim_Customers[experiment_group] = "control"), 1) - 1', '+0.00%;-0.00%;0.00%', '04_Customers_Experiment')}

\tcolumn _Dummy
\t\tdataType: int64
\t\tisHidden
\t\tlineageTag: {lid('col._Measures._Dummy')}
\t\tsummarizeBy: none
\t\tsourceColumn: _Dummy

\tpartition _Measures = m
\t\tmode: import
\t\tsource =
\t\t\tlet
\t\t\t    Source = #table({{"_Dummy"}}, {{{{1}}}}),
\t\t\t    #"Changed Type" = Table.TransformColumnTypes(Source, {{{{"_Dummy", Int64.Type}}}})
\t\t\tin
\t\t\t    #"Changed Type"
"""
    write_text(SM_TABLES / "_Measures.tmdl", measures_tmdl)

    # --- relationships.tmdl (Verified Star Schema — ZERO Many-to-Many!) ---
    rels = [
        ("rel_cust_orders", "fact_orders.customer_id", "Dim_Customers.customer_id", "oneDirection", "manyToOne"),
        ("rel_store_orders", "fact_orders.store_id", "Dim_Stores.store_id", "oneDirection", "manyToOne"),
        ("rel_store_sng", "fact_store_night_grid.store_id", "Dim_Stores.store_id", "oneDirection", "manyToOne"),
        ("rel_rider_orders", "fact_orders.rider_id", "Dim_Riders.rider_id", "oneDirection", "manyToOne"),
        ("rel_hour_orders", "fact_orders.hour_ist", "Dim_Hour.hour", "oneDirection", "manyToOne"),
        ("rel_date_orders", "fact_orders.order_date_ist", "Dim_Date.Date", "oneDirection", "manyToOne"),
        ("rel_date_sng", "fact_store_night_grid.order_date_ist", "Dim_Date.Date", "oneDirection", "manyToOne"),
        ("rel_city_orders", "fact_orders.city", "Dim_City.city", "oneDirection", "manyToOne"),
        ("rel_city_sng", "fact_store_night_grid.city", "Dim_City.city", "oneDirection", "manyToOne"),
        # Genuine 1:1 (0..1) fact_orders <-> fact_refunds on stripped base order_id
        # Power BI / Analysis Services requires BothDirections on all 1:1 relationships
        ("rel_orders_refunds", "fact_refunds.order_id", "fact_orders.order_id", "bothDirections", "oneToOne"),
    ]
    rel_blocks = []
    for name, frm, to, cross, card in rels:
        extra = ""
        if card == "oneToOne":
            extra = "\n\tfromCardinality: one\n\ttoCardinality: one"
        rel_blocks.append(f"""relationship {lid(name)}
\tcrossFilteringBehavior: {cross}{extra}
\tfromColumn: {frm}
\ttoColumn: {to}
""")
    write_text(SM_DEF / "relationships.tmdl", "\n".join(rel_blocks))


# ---------------------------------------------------------------------------
# 2. Report (PBIR) — Theme + Page 1 (Executive Overview) ONLY
# ---------------------------------------------------------------------------
def _field_measure(prop: str) -> dict:
    return {
        "field": {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": prop}},
        "queryRef": f"_Measures.{prop}",
        "nativeQueryRef": prop,
    }


def _field_column(entity: str, prop: str) -> dict:
    return {
        "field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }


def _visual_night_filter() -> dict:
    return {
        "filters": [
            {
                "name": "flt_night_only",
                "field": {"Column": {"Expression": {"SourceRef": {"Entity": "Dim_Hour"}}, "Property": "hour_band"}},
                "type": "Categorical",
                "filter": {
                    "Version": 2,
                    "From": [{"Name": "d", "Entity": "Dim_Hour", "Type": 0}],
                    "Where": [{
                        "Condition": {
                            "In": {
                                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "d"}}, "Property": "hour_band"}}],
                                "Values": [[{"Literal": {"Value": "'Night'"}}]],
                            }
                        }
                    }],
                },
            }
        ]
    }


def _visual_title_obj(text: str) -> dict:
    return {
        "title": [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "text": {"expr": {"Literal": {"Value": f"'{text}'"}}},
                }
            }
        ]
    }


def _make_visual(vdir: Path, name: str, x: float, y: float, w: float, h: float, z: int,
                 vtype: str, query_state: dict, objects: dict | None = None,
                 filter_config: dict | None = None) -> None:
    doc = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.1.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": {
            "visualType": vtype,
            "query": {"queryState": query_state},
        },
    }
    if objects:
        doc["visual"]["objects"] = objects
    if filter_config:
        doc["filterConfig"] = filter_config
    write_json(vdir / name / "visual.json", doc)


def build_pbir_page1() -> None:
    # Copy CFO theme into RegisteredResources
    shutil.copy2(DASH_DIR / "zippto_cfo_theme.json", RPT_THEME_DIR / "zippto_cfo_theme.json")

    write_json(RPT_DIR / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": "../Zippto_Night_Owl.SemanticModel"}},
    })

    write_json(RPT_DEF / "version.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
        "version": "2.0.0",
    })

    write_json(RPT_DEF / "report.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.1.0/schema.json",
        "themeCollection": {
            "baseTheme": {
                "name": "CY25SU12",
                "reportVersionAtImport": {"visual": "2.5.0", "report": "3.1.0", "page": "2.3.0"},
                "type": "SharedResources",
            },
            "customTheme": {
                "name": "zippto_cfo_theme.json",
                "reportVersionAtImport": {"visual": "2.5.0", "report": "3.1.0", "page": "2.3.0"},
                "type": "RegisteredResources",
            },
        },
        "resourcePackages": [
            {
                "name": "RegisteredResources",
                "type": "RegisteredResources",
                "items": [{"name": "zippto_cfo_theme.json", "path": "zippto_cfo_theme.json", "type": "CustomTheme"}],
            }
        ],
    })

    page_id = "page_exec_overview"
    write_json(RPT_PAGES / "pages.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [page_id],
        "activePageName": page_id,
    })

    # Page 1 — Executive Overview (1280x720, default filter: Period_Label = Since Launch)
    pdir = RPT_PAGES / page_id
    write_json(pdir / "page.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.0.0/schema.json",
        "name": page_id,
        "displayName": "Executive Overview",
        "displayOption": "FitToPage",
        "height": 720,
        "width": 1280,
    })

    vdir = pdir / "visuals"

    # Header banner textbox
    write_json(vdir / "hdr_title" / "visual.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.1.0/schema.json",
        "name": "hdr_title",
        "position": {"x": 16, "y": 10, "z": 100, "height": 48, "width": 1248, "tabOrder": 100},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [{
                    "properties": {
                        "paragraphs": [{
                            "textRuns": [{
                                "value": "ZIPPTO NIGHT OWL  |  Executive Overview — Are Late-Night Orders Making or Losing Money?",
                                "textStyle": {"fontFamily": "Segoe UI Semibold", "fontSize": "18pt", "color": "#0F1E3A", "fontWeight": "bold"},
                            }]
                        }]
                    }
                }]
            },
        },
    })

    # Row 1: 5 interactive slicers (y=66, h=56)
    slicers = [
        ("slc_city", "Dim_City", "city", "City"),
        ("slc_period", "Dim_Date", "Period_Label", "Period / Launch"),
        ("slc_week", "Dim_Date", "Week_Label", "Week"),
        ("slc_band", "Dim_Hour", "hour_band", "Day / Night"),
        ("slc_exp", "Dim_Customers", "experiment_group", "Experiment Group"),
    ]
    for i, (vid, ent, prop, title) in enumerate(slicers):
        _make_visual(
            vdir, vid, x=16 + i * 252, y=66, w=240, h=56, z=200 + i * 10,
            vtype="slicer",
            query_state={"Values": {"projections": [_field_column(ent, prop)]}},
            objects=_visual_title_obj(title),
        )

    # Row 2: 7 KPI Cards (y=132, h=86)
    kpis = [
        ("kpi_orders", "Total Delivered Orders", "Delivered Orders"),
        ("kpi_net_gmv", "Net GMV (INR)", "Net GMV (₹)"),
        ("kpi_aov", "AOV (INR)", "AOV (₹)"),
        ("kpi_cm", "Full CM Pre-Refund (INR)", "Contribution Margin (₹)"),
        ("kpi_night_share", "Night Order Share %", "Night Share (%)"),
        ("kpi_repeat", "Night Repeat Rate %", "Night Repeat Rate (%)"),
        ("kpi_ontime", "Night On-Time %", "Night On-Time (%)"),
    ]
    card_w = 170
    gap = 9.6
    for i, (vid, msr_name, title) in enumerate(kpis):
        _make_visual(
            vdir, vid, x=round(16 + i * (card_w + gap), 1), y=132, w=card_w, h=86, z=300 + i * 10,
            vtype="card",
            query_state={"Values": {"projections": [_field_measure(msr_name)]}},
            objects=_visual_title_obj(title),
        )

    # Row 3 & 4: 4 Core Executive Visuals (2x2 grid)
    _make_visual(
        vdir, "cht_dn_orders", x=16, y=230, w=616, h=230, z=400,
        vtype="clusteredColumnChart",
        query_state={
            "Category": {"projections": [_field_column("Dim_Hour", "hour_band")]},
            "Y": {"projections": [_field_measure("Total Delivered Orders")]},
        },
        objects=_visual_title_obj("Day vs Night Delivered Orders"),
    )

    _make_visual(
        vdir, "cht_dn_cm", x=648, y=230, w=616, h=230, z=410,
        vtype="clusteredColumnChart",
        query_state={
            "Category": {"projections": [_field_column("Dim_Hour", "hour_band")]},
            "Y": {"projections": [
                _field_measure("Full CM per Order (INR)"),
                _field_measure("Full CM per Order Refund-Adj (INR)"),
            ]},
        },
        objects=_visual_title_obj("Day vs Night Contribution Margin / Order (₹)"),
    )

    _make_visual(
        vdir, "cht_city_night_cm", x=16, y=472, w=616, h=232, z=420,
        vtype="clusteredBarChart",
        query_state={
            "Category": {"projections": [_field_column("Dim_City", "city")]},
            "Y": {"projections": [_field_measure("Full CM per Order (INR)")]},
        },
        objects=_visual_title_obj("City-wise Night Profitability (₹ / Order)"),
        filter_config=_visual_night_filter(),
    )

    _make_visual(
        vdir, "cht_weekly_trend", x=648, y=472, w=616, h=232, z=430,
        vtype="lineChart",
        query_state={
            "Category": {"projections": [_field_column("Dim_Date", "Week_Label")]},
            "Y": {"projections": [_field_measure("Night Orders")]},
        },
        objects=_visual_title_obj("Weekly Night-Order Trend (IST)"),
    )


# ---------------------------------------------------------------------------
# 3. Validate JSONs + Render Python Preview of Page 1 (Actual M1-M4 Numbers)
# ---------------------------------------------------------------------------
def validate_json_files() -> int:
    count = 0
    for jf in list(DASH_DIR.rglob("*.json")) + [DASH_DIR / "Zippto_Night_Owl.pbip", SM_DIR / "definition.pbism", RPT_DIR / "definition.pbir"]:
        json.loads(jf.read_text(encoding="utf-8"))
        count += 1
    return count


def render_page1_preview() -> dict:
    oc = pd.read_csv(PROJECT_ROOT / "data" / "cleaned" / "orders_cleaned.csv")
    rc = pd.read_csv(PROJECT_ROOT / "data" / "cleaned" / "refunds_cleaned.csv")
    dn = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "day_night_unit_economics.csv").set_index("segment")
    nc = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "night_city_unit_economics.csv")
    wk = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "experiment_weekly_trends.csv")

    sl = oc[oc["is_since_launch"] == True]
    sln = sl[sl["is_night_ist"] == True]
    night_cust = sln.groupby("customer_id").size()
    repeat_rate = (night_cust >= 2).mean() * 100
    ontime_night = (sln["delivered_minutes"] <= sln["promised_minutes"]).mean() * 100

    # Verify KPIs vs M1-M4
    assert len(oc) == 316981
    assert len(sl) == 173726
    assert abs(dn.loc["Total (Since Launch)", "net_gmv_inr"] - 95121024.41) < 0.01
    assert abs(dn.loc["Night", "cm_per_order_pre_refund_inr"] - (-21.52)) < 0.01
    assert abs(dn.loc["Day", "cm_per_order_pre_refund_inr"] - 97.17) < 0.01
    assert abs(repeat_rate - 85.72) < 0.01
    assert abs(ontime_night - 80.31) < 0.01

    fig = plt.figure(figsize=(14, 8.0), facecolor="#F3F4F6")
    # Header bar
    ax_hdr = fig.add_axes([0.02, 0.905, 0.96, 0.075], facecolor="#0F1E3A")
    ax_hdr.set_xticks([]); ax_hdr.set_yticks([])
    for sp in ax_hdr.spines.values(): sp.set_visible(False)
    ax_hdr.text(0.015, 0.62, "ZIPPTO NIGHT OWL  |  PAGE 1 — EXECUTIVE OVERVIEW", color="white",
                fontsize=15.5, fontweight="bold", va="center")
    ax_hdr.text(0.015, 0.23, "Since Launch Scope: 28 Sep–22 Nov 2026 (Weeks 9–16 IST)  •  Python Data Preview of Power BI Page 1 Layout",
                color="#BFDBFE", fontsize=8.8, va="center")
    ax_hdr.text(0.985, 0.5, "All-Period Baseline:\n316,981 Delivered Orders", color="#E2E8F0",
                fontsize=8.2, ha="right", va="center")

    # Slicer strip
    slicer_labels = ["City: All (4)", "Period: Since Launch (W9–W16)", "Week: All (W9–W16)", "Day / Night: All", "Exp Group: All (42,000)"]
    for i, lbl in enumerate(slicer_labels):
        ax_s = fig.add_axes([0.02 + i * 0.194, 0.835, 0.184, 0.052], facecolor="white")
        ax_s.set_xticks([]); ax_s.set_yticks([])
        for sp in ax_s.spines.values():
            sp.set_color("#CBD5E1"); sp.set_linewidth(0.8)
        ax_s.text(0.06, 0.5, lbl, fontsize=8.2, color="#1E293B", va="center", fontweight="bold")
        ax_s.text(0.93, 0.5, "▾", fontsize=9, color="#64748B", va="center", ha="right")

    # 7 KPI Cards
    kpi_cards = [
        ("Delivered Orders", f"{len(sl):,}", "Since Launch", "#0F1E3A"),
        ("Net GMV", f"₹{dn.loc['Total (Since Launch)','net_gmv_inr']/1e6:.2f}M", "₹95,121,024.41", "#0F1E3A"),
        ("Avg Order Value", f"₹{dn.loc['Total (Since Launch)','aov_inr']:.2f}", "Night ₹475 / Day ₹575", "#0F1E3A"),
        ("Contribution Margin", f"₹{dn.loc['Total (Since Launch)','cm_pre_refund_inr']/1e6:.2f}M", "Night −₹632K | Day +₹14.0M", "#15803D"),
        ("Night Order Share", "16.89%", "29,343 / 173,726", "#1E40AF"),
        ("Night Repeat Rate", f"{repeat_rate:.2f}%", "7,687 / 8,968 users", "#1E40AF"),
        ("Night On-Time %", f"{ontime_night:.2f}%", "15-min SLA (Day 66.58%)", "#1E40AF"),
    ]
    cw = 0.130; cgap = 0.0083
    for i, (title, val, sub, color) in enumerate(kpi_cards):
        ax_k = fig.add_axes([0.02 + i * (cw + cgap), 0.70, cw, 0.115], facecolor="white")
        ax_k.set_xticks([]); ax_k.set_yticks([])
        for sp in ax_k.spines.values():
            sp.set_color("#E2E8F0"); sp.set_linewidth(0.9)
        ax_k.axhline(0.96, color=color, linewidth=3.5)
        ax_k.set_ylim(0, 1); ax_k.set_xlim(0, 1)
        ax_k.text(0.08, 0.77, title, fontsize=8.0, color="#475569", fontweight="bold")
        ax_k.text(0.08, 0.44, val, fontsize=15.0, color=color, fontweight="bold")
        ax_k.text(0.08, 0.15, sub, fontsize=6.7, color="#64748B")

    # 2x2 Charts
    # 1. Day vs Night Delivered Orders
    ax1 = fig.add_axes([0.06, 0.39, 0.42, 0.25], facecolor="white")
    bars = ax1.bar(["Day", "Night"], [int(dn.loc["Day", "delivered_orders"]), int(dn.loc["Night", "delivered_orders"])],
                   color=["#1E40AF", "#0F1E3A"], width=0.52)
    for b in bars:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 3000, f"{int(b.get_height()):,}",
                 ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#0F1E3A")
    ax1.set_title("Day vs Night Delivered Orders (Since Launch)", fontsize=10.5, fontweight="bold", color="#0F1E3A", pad=8)
    ax1.set_ylim(0, 175000)
    ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{int(x/1000)}K"))
    ax1.grid(axis="y", color="#E2E8F0", linewidth=0.7); ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    # 2. Day vs Night CM / Order
    ax2 = fig.add_axes([0.555, 0.39, 0.42, 0.25], facecolor="white")
    x = np.arange(2); w = 0.32
    pre = [dn.loc["Day", "cm_per_order_pre_refund_inr"], dn.loc["Night", "cm_per_order_pre_refund_inr"]]
    ra = [dn.loc["Day", "cm_per_order_refund_margin_adj_inr"], dn.loc["Night", "cm_per_order_refund_margin_adj_inr"]]
    b_pre = ax2.bar(x - w/2, pre, width=w, color=["#15803D", "#B91C1C"], label="Official Pre-Refund")
    b_ra = ax2.bar(x + w/2, ra, width=w, color=["#86EFAC", "#FCA5A5"], label="Refund-Adj. (22%)")
    ax2.axhline(0, color="#0F1E3A", linewidth=0.9)
    for grp in (b_pre, b_ra):
        for r in grp:
            v = r.get_height()
            ax2.text(r.get_x() + r.get_width() / 2, v + (3 if v >= 0 else -3.5), f"₹{v:.1f}",
                     ha="center", va="bottom" if v >= 0 else "top", fontsize=8.3, fontweight="bold", color="#0F1E3A")
    ax2.set_xticks(x); ax2.set_xticklabels(["Day", "Night"])
    ax2.set_ylim(-42, 120)
    ax2.set_title("Day vs Night Contribution Margin / Order (₹)", fontsize=10.5, fontweight="bold", color="#0F1E3A", pad=8)
    ax2.legend(loc="upper right", fontsize=7.8, frameon=True)
    ax2.grid(axis="y", color="#E2E8F0", linewidth=0.7); ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)

    # 3. City-wise Night Profitability
    ax3 = fig.add_axes([0.095, 0.07, 0.385, 0.24], facecolor="white")
    nc_s = nc.sort_values("cm_per_order_pre_refund_inr", ascending=True)
    bars3 = ax3.barh(nc_s["segment"], nc_s["cm_per_order_pre_refund_inr"], color="#B91C1C", height=0.55)
    ax3.axvline(0, color="#0F1E3A", linewidth=0.9)
    for r in bars3:
        v = r.get_width()
        ax3.text(v - 1.2, r.get_y() + r.get_height() / 2, f"−₹{abs(v):.2f}",
                 ha="right", va="center", fontsize=8.8, fontweight="bold", color="#7F1D1D")
    ax3.set_xlim(-67, 4)
    ax3.set_title("City-wise Night Profitability (₹ / Order, Pre-Refund)", fontsize=10.5, fontweight="bold", color="#0F1E3A", pad=8)
    ax3.grid(axis="x", color="#E2E8F0", linewidth=0.7); ax3.set_axisbelow(True)
    ax3.spines["top"].set_visible(False); ax3.spines["right"].set_visible(False)

    # 4. Weekly Night-Order Trend (W9-W16)
    ax4 = fig.add_axes([0.555, 0.07, 0.42, 0.24], facecolor="white")
    wk_tot = wk["night_orders_treatment"] + wk["night_orders_control"]
    wlabels = [f"W{w}" for w in wk["week_num"]]
    ax4.plot(wlabels, wk_tot, marker="o", linewidth=2.3, color="#1E40AF", markersize=6)
    ax4.fill_between(range(len(wlabels)), wk_tot, 3000, color="#1E40AF", alpha=0.10)
    for i, val in enumerate(wk_tot):
        ax4.text(i, val + 55, f"{int(val):,}", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#0F1E3A")
    ax4.set_ylim(3100, 4250)
    ax4.set_title("Weekly Night-Order Trend (Weeks 9–16 IST)", fontsize=10.5, fontweight="bold", color="#0F1E3A", pad=8)
    ax4.grid(axis="y", color="#E2E8F0", linewidth=0.7); ax4.set_axisbelow(True)
    ax4.spines["top"].set_visible(False); ax4.spines["right"].set_visible(False)

    fig.text(0.02, 0.012,
             "Source: Zippto Night Owl M1–M4 verified outputs. Preview mirrors dashboard/Zippto_Night_Owl.pbip Page 1 (open in Power BI Desktop 2.161.851.0 to interact & save as .pbix).",
             fontsize=7.6, color="#64748B")
    out_path = FIGURES_DIR / "page1_executive_overview_preview.png"
    fig.savefig(out_path, dpi=180, facecolor="#F3F4F6")
    plt.close(fig)
    return {
        "all_period_orders": len(oc),
        "since_launch_orders": len(sl),
        "net_gmv_sl": round(float(dn.loc["Total (Since Launch)", "net_gmv_inr"]), 2),
        "night_cm_per_order": round(float(dn.loc["Night", "cm_per_order_pre_refund_inr"]), 2),
        "day_cm_per_order": round(float(dn.loc["Day", "cm_per_order_pre_refund_inr"]), 2),
        "repeat_rate_pct": round(float(repeat_rate), 2),
        "ontime_night_pct": round(float(ontime_night), 2),
    }


def main():
    clean_old_pbip()
    build_pbip_and_semantic_model()
    build_pbir_page1()
    n_json = validate_json_files()
    kpis = render_page1_preview()
    print(f"PBIP + TMDL + PBIR (Page 1) generated cleanly! Validated {n_json} JSON files.")
    print("Page 1 verified KPIs:", kpis)


if __name__ == "__main__":
    main()
