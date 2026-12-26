"""
Add Page 2 - Night Unit Economics (PBIR) + Page 2 Inline Measures (TMDL)
Project: Zippto Night Owl - Are Late-Night Orders Making or Losing Money?

IMPORTANT:
  - Leaves Page 1 (page_exec_overview/) 100% UNTOUCHED.
  - Leaves all 35 existing Page 1 measures in _Measures.tmdl UNTOUCHED.
  - Leaves M1-M4 outputs 100% UNTOUCHED.
  - Uses inline DAX syntax after '=' so TMDL NEVER swallows metadata properties.
"""

from pathlib import Path
import json
import uuid
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DASH_DIR = PROJECT_ROOT / "dashboard"
SM_TABLES = DASH_DIR / "Zippto_Night_Owl.SemanticModel" / "definition" / "tables"
RPT_PAGES = DASH_DIR / "Zippto_Night_Owl.Report" / "definition" / "pages"
FIGURES_DIR = PROJECT_ROOT / "outputs" / "figures"

PAGE2_ID = "page_night_unit_econ"


def lid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"zippto-night-owl.{seed}"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Append ONLY New Page 2 Inline Measures to _Measures.tmdl
# ---------------------------------------------------------------------------
def append_page2_measures() -> int:
    tmdl_path = SM_TABLES / "_Measures.tmdl"
    text = tmdl_path.read_text(encoding="utf-8")

    # Idempotency: remove previous Page 2 block only if re-running
    old_marker = "\t// --- Page 2: Night Unit Economics Measures ---"
    if old_marker in text:
        idx = text.index(old_marker)
        end_idx = text.index("\tcolumn _Dummy", idx)
        text = text[:idx] + text[end_idx:]
    marker = "\t/// Page 2: Night Unit Economics Measures"
    if marker in text:
        idx = text.index(marker)
        end_idx = text.index("\tcolumn _Dummy", idx)
        text = text[:idx] + text[end_idx:]

    def msr(name: str, expr: str, fmt: str | None = None, folder: str = "05_Page2_NightUnitEcon") -> str:
        lines = [f"\tmeasure '{name}' = {expr}"]
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tdisplayFolder: {folder}")
        lines.append(f"\t\tlineageTag: {lid(f'measure.p2.{name}')}")
        lines.append("")
        return "\n".join(lines)

    new_measures = [
        ("Night Net Revenue (INR)",
         'CALCULATE([Net Revenue (INR)], Dim_Hour[hour_band] = "Night")',
         "₹#,##0.00"),
        ("Night Rider Cost (INR)",
         'CALCULATE([Rider Cost (INR)], Dim_Hour[hour_band] = "Night")',
         "₹#,##0.00"),
        ("Night Packaging Cost (INR)",
         'CALCULATE([Packaging Cost (INR)], Dim_Hour[hour_band] = "Night")',
         "₹#,##0.00"),
        ("Night Store Cost (INR)",
         'CALCULATE([Fixed Night Store Cost (INR)], Dim_Hour[hour_band] = "Night")',
         "₹#,##0.00"),
        ("Night Rider Cost / Order (INR)",
         "DIVIDE([Night Rider Cost (INR)], [Night Orders], 0)",
         "₹#,##0.00"),
        ("Night Packaging Cost / Order (INR)",
         "DIVIDE([Night Packaging Cost (INR)], [Night Orders], 0)",
         "₹#,##0.00"),
        ("Night Store Cost / Order (INR)",
         "DIVIDE([Night Store Cost (INR)], [Night Orders], 0)",
         "₹#,##0.00"),
        ("Night Variable CM (Pre-Refund, INR)",
         'CALCULATE([Variable CM Pre-Refund (INR)], Dim_Hour[hour_band] = "Night")',
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("Night Variable CM / Order (INR)",
         "DIVIDE([Night Variable CM (Pre-Refund, INR)], [Night Orders], 0)",
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("Night Total CM (Pre-Refund, INR)",
         "[Night Variable CM (Pre-Refund, INR)] - [Night Store Cost (INR)]",
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("Night CM / Order (Pre-Refund, INR)",
         "DIVIDE([Night Total CM (Pre-Refund, INR)], [Night Orders], 0)",
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("Night Refund Margin Adj 22% (INR)",
         'CALCULATE([Refund Margin Adj 22% (INR)], Dim_Hour[hour_band] = "Night")',
         "₹#,##0.00"),
        ("Night Total CM (Refund-Adj, INR)",
         "[Night Total CM (Pre-Refund, INR)] - [Night Refund Margin Adj 22% (INR)]",
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("Night CM / Order (Refund-Adj, INR)",
         "DIVIDE([Night Total CM (Refund-Adj, INR)], [Night Orders], 0)",
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("Eligible Store-Nights",
         "COUNTROWS(fact_store_night_grid)",
         "#,##0"),
        ("Zero-Order Store-Nights",
         "CALCULATE(COUNTROWS(fact_store_night_grid), fact_store_night_grid[is_zero_order_night] = TRUE())",
         "#,##0"),
        ("Avg Orders / Store-Night",
         "DIVIDE([Night Orders], [Eligible Store-Nights], 0)",
         "0.00"),
        ("Breakeven Orders / Store-Night",
         "IF([Night Variable CM / Order (INR)] > 0, DIVIDE(2300, [Night Variable CM / Order (INR)], 0), BLANK())",
         "0.0"),
        ("Allocated Store Cost (Hour-Safe, INR)",
         'IF(NOT ISINSCOPE(Dim_Hour[hour_label]) && NOT ISFILTERED(Dim_Hour[hour]), [Fixed Night Store Cost (INR)], IF(SELECTEDVALUE(Dim_Hour[hour_band]) = "Night" || SELECTEDVALUE(Dim_Hour[hour], -1) IN {0, 1, 2, 3}, DIVIDE([Night Orders], CALCULATE([Night Orders], REMOVEFILTERS(Dim_Hour[hour_label], Dim_Hour[hour])), 0) * CALCULATE([Night Store Cost (INR)], REMOVEFILTERS(Dim_Hour[hour_label], Dim_Hour[hour])), 0))',
         "₹#,##0.00"),
        ("Full CM / Order (Hour-Safe, INR)",
         "DIVIDE([Variable CM Pre-Refund (INR)] - [Allocated Store Cost (Hour-Safe, INR)], [Total Delivered Orders], 0)",
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("Full CM / Order RefAdj (Hour-Safe, INR)",
         "DIVIDE([Variable CM Refund-Adj (INR)] - [Allocated Store Cost (Hour-Safe, INR)], [Total Delivered Orders], 0)",
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("Store-Night CM (Pre-Refund, INR)",
         "SUM(fact_store_night_grid[cm_pre_refund_inr])",
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("Store-Night CM / Order (Pre-Refund, INR)",
         "DIVIDE(SUM(fact_store_night_grid[cm_pre_refund_inr]), SUM(fact_store_night_grid[delivered_orders]), 0)",
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("Store-Night CM / Order (Refund-Adj, INR)",
         "DIVIDE(SUM(fact_store_night_grid[cm_refund_margin_adj_inr]), SUM(fact_store_night_grid[delivered_orders]), 0)",
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
    ]

    block = "\n" + "\n".join(msr(*m) for m in new_measures) + "\n"
    insert_at = text.index("\tcolumn _Dummy")
    updated = text[:insert_at] + block + text[insert_at:]
    tmdl_path.write_text(updated, encoding="utf-8")
    return len(new_measures)


# ---------------------------------------------------------------------------
# 2. PBIR Helpers & Page 2 Layout (1280 x 720, CFO Theme)
# ---------------------------------------------------------------------------
def _fm(prop: str) -> dict:
    return {
        "field": {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": prop}},
        "queryRef": f"_Measures.{prop}",
        "nativeQueryRef": prop,
    }


def _fc(entity: str, prop: str) -> dict:
    return {
        "field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }


def _title(text: str) -> dict:
    return {
        "title": [{
            "properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "text": {"expr": {"Literal": {"Value": f"'{text}'"}}},
            }
        }]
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


def build_page2_pbir() -> None:
    # Update pages.json — keep Page 1 first in tab order, activate Page 2 for review
    write_json(RPT_PAGES / "pages.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": ["page_exec_overview", PAGE2_ID],
        "activePageName": PAGE2_ID,
    })

    pdir = RPT_PAGES / PAGE2_ID
    write_json(pdir / "page.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.0.0/schema.json",
        "name": PAGE2_ID,
        "displayName": "Night Unit Economics",
        "displayOption": "FitToPage",
        "height": 720,
        "width": 1280,
    })

    vdir = pdir / "visuals"

    # Header Banner
    write_json(vdir / "p2_hdr" / "visual.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.1.0/schema.json",
        "name": "p2_hdr",
        "position": {"x": 16, "y": 8, "z": 100, "height": 42, "width": 1248, "tabOrder": 100},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [{
                    "properties": {
                        "paragraphs": [{
                            "textRuns": [{
                                "value": "ZIPPTO NIGHT OWL  |  Night Unit Economics — Fixed Store Overhead Drives Night Losses",
                                "textStyle": {"fontFamily": "Segoe UI Semibold", "fontSize": "16pt", "color": "#0F1E3A", "fontWeight": "bold"},
                            }]
                        }]
                    }
                }]
            },
        },
    })

    # Row 1: 6 Interactive Slicers (y=54, h=52)
    slicers = [
        ("p2_slc_city", "Dim_City", "city", "City"),
        ("p2_slc_period", "Dim_Date", "Period_Label", "Period"),
        ("p2_slc_week", "Dim_Date", "Week_Label", "Week"),
        ("p2_slc_date", "Dim_Date", "Date", "Date"),
        ("p2_slc_band", "Dim_Hour", "hour_band", "Night / Day"),
        ("p2_slc_exp", "Dim_Customers", "experiment_group", "Exp Group"),
    ]
    sw = 200; sgap = 9.6
    for i, (vid, ent, prop, title) in enumerate(slicers):
        _make_visual(
            vdir, vid, x=round(16 + i * (sw + sgap), 1), y=54, w=sw, h=52, z=200 + i * 10,
            vtype="slicer",
            query_state={"Values": {"projections": [_fc(ent, prop)]}},
            objects=_title(title),
        )

    # Row 2: 6 Night KPI Cards (y=114, h=80)
    kpis = [
        ("p2_kpi_orders", "Night Orders", "Night Delivered Orders"),
        ("p2_kpi_rev", "Night Net Revenue (INR)", "Night Net Revenue (₹)"),
        ("p2_kpi_cm_ord", "Night CM / Order (Pre-Refund, INR)", "Night CM / Order (₹)"),
        ("p2_kpi_cm_tot", "Night Total CM (Pre-Refund, INR)", "Total Night Loss (₹)"),
        ("p2_kpi_rider", "Night Rider Cost / Order (INR)", "Rider Cost / Order (₹)"),
        ("p2_kpi_store", "Night Store Cost / Order (INR)", "Store Cost / Order (₹)"),
    ]
    kw = 200; kgap = 9.6
    for i, (vid, mname, title) in enumerate(kpis):
        _make_visual(
            vdir, vid, x=round(16 + i * (kw + kgap), 1), y=114, w=kw, h=80, z=300 + i * 10,
            vtype="card",
            query_state={"Values": {"projections": [_fm(mname)]}},
            objects=_title(title),
        )

    # Row 3 (y=204, h=244): Hourly CM (24h) | City Night CM | Night Cost Breakdown
    _make_visual(
        vdir, "p2_cht_hourly", x=16, y=204, w=540, h=244, z=400,
        vtype="clusteredColumnChart",
        query_state={
            "Category": {"projections": [_fc("Dim_Hour", "hour_label")]},
            "Y": {"projections": [
                _fm("Full CM / Order (Hour-Safe, INR)"),
                _fm("Full CM / Order RefAdj (Hour-Safe, INR)"),
            ]},
        },
        objects=_title("24-Hour CM / Order (IST): Pre-Refund vs Refund-Adj."),
    )

    _make_visual(
        vdir, "p2_cht_city", x=568, y=204, w=348, h=244, z=410,
        vtype="clusteredBarChart",
        query_state={
            "Category": {"projections": [_fc("Dim_City", "city")]},
            "Y": {"projections": [
                _fm("Night CM / Order (Pre-Refund, INR)"),
                _fm("Night CM / Order (Refund-Adj, INR)"),
            ]},
        },
        objects=_title("City Night CM / Order (₹)"),
    )

    _make_visual(
        vdir, "p2_cht_costs", x=928, y=204, w=336, h=244, z=420,
        vtype="clusteredColumnChart",
        query_state={
            "Y": {"projections": [
                _fm("Night Store Cost (INR)"),
                _fm("Night Rider Cost (INR)"),
                _fm("Night Packaging Cost (INR)"),
            ]},
        },
        objects=_title("Night Costs: Store vs Rider vs Pkg (₹)"),
    )

    # Row 4 (y=460, h=248): Store-Night Profitability Table | Actual vs Break-Even Chart
    _make_visual(
        vdir, "p2_tbl_stores", x=16, y=460, w=796, h=248, z=430,
        vtype="tableEx",
        query_state={
            "Values": {"projections": [
                _fc("Dim_Stores", "store_id"),
                _fc("Dim_Stores", "city"),
                _fm("Eligible Store-Nights"),
                _fm("Zero-Order Store-Nights"),
                _fm("Avg Orders / Store-Night"),
                _fm("Night Store Cost / Order (INR)"),
                _fm("Store-Night CM / Order (Pre-Refund, INR)"),
                _fm("Store-Night CM / Order (Refund-Adj, INR)"),
                _fm("Store-Night CM (Pre-Refund, INR)"),
            ]},
        },
        objects=_title("Store-Night Profitability (16 Night-Enabled Stores, 0 Zero-Order Nights)"),
    )

    _make_visual(
        vdir, "p2_cht_be", x=824, y=460, w=440, h=248, z=440,
        vtype="clusteredBarChart",
        query_state={
            "Category": {"projections": [_fc("Dim_City", "city")]},
            "Y": {"projections": [
                _fm("Avg Orders / Store-Night"),
                _fm("Breakeven Orders / Store-Night"),
            ]},
        },
        objects=_title("Actual vs Break-Even Orders / Store-Night"),
    )


# ---------------------------------------------------------------------------
# 3. Render Verified Python Preview PNG for Page 2
# ---------------------------------------------------------------------------
def render_page2_preview() -> dict:
    dn = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "day_night_unit_economics.csv").set_index("segment")
    hr = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "hourly_unit_economics.csv")
    nc = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "night_city_unit_economics.csv")
    sp = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "store_night_profitability.csv")
    cb = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "cost_breakdown.csv")

    n_night = int(dn.loc["Night", "delivered_orders"])
    cm_pre = float(dn.loc["Night", "cm_per_order_pre_refund_inr"])
    cm_ra = float(dn.loc["Night", "cm_per_order_refund_margin_adj_inr"])
    cm_tot = float(dn.loc["Night", "cm_pre_refund_inr"])
    rider_po = float(dn.loc["Night", "rider_cost_per_order_inr"])
    pkg_po = float(dn.loc["Night", "packaging_cost_per_order_inr"])
    store_po = float(dn.loc["Night", "store_cost_per_order_inr"])
    var_cm_po = float(dn.loc["Night", "net_revenue_per_order_inr"]) - rider_po - pkg_po
    be_orders = 2300.0 / var_cm_po

    assert n_night == 29343
    assert abs(cm_pre - (-21.52)) < 0.01
    assert abs(cm_ra - (-24.36)) < 0.01
    assert abs(cm_tot - (-631513.43)) < 0.02
    assert rider_po == 58.0 and pkg_po == 7.0
    assert abs(store_po - 70.23) < 0.01

    fig = plt.figure(figsize=(14.4, 8.2), facecolor="#F3F4F6")
    ax_hdr = fig.add_axes([0.02, 0.905, 0.96, 0.075], facecolor="#0F1E3A")
    ax_hdr.set_xticks([]); ax_hdr.set_yticks([])
    for spn in ax_hdr.spines.values(): spn.set_visible(False)
    ax_hdr.text(0.015, 0.62, "ZIPPTO NIGHT OWL  |  PAGE 2 — NIGHT UNIT ECONOMICS", color="white",
                fontsize=15.5, fontweight="bold", va="center")
    ax_hdr.text(0.015, 0.23, "Since Launch (28 Sep–22 Nov 2026 IST)  •  Fixed Store Cost (₹2,300/store-night = 51.93% of Night Costs) Drives Losses",
                color="#BFDBFE", fontsize=8.8, va="center")
    ax_hdr.text(0.985, 0.5, "Break-Even Target:\n~47.2 Orders / Store-Night", color="#FCA5A5",
                fontsize=8.4, ha="right", va="center", fontweight="bold")

    kpis = [
        ("Night Orders", f"{n_night:,}", "896 store-nights (0 zero)", "#0F1E3A"),
        ("Night Net Revenue", f"₹{dn.loc['Night','net_revenue_inr']/1e6:.2f}M", "₹113.71 / order", "#1E40AF"),
        ("Night CM / Order", f"−₹{abs(cm_pre):.2f}", f"Ref.-adj: −₹{abs(cm_ra):.2f}/ord", "#B91C1C"),
        ("Total Night Loss", f"−₹{abs(cm_tot)/1e3:.1f}K", "Ref.-adj: −₹714.9K", "#B91C1C"),
        ("Rider Cost / Order", f"₹{rider_po:.2f}", "42.89% of night costs", "#0F1E3A"),
        ("Store Cost / Order", f"₹{store_po:.2f}", "51.93% (Biggest cost!)", "#D97706"),
    ]
    cw = 0.153; cgap = 0.0084
    for i, (t, v, s, c) in enumerate(kpis):
        ax_k = fig.add_axes([0.02 + i * (cw + cgap), 0.76, cw, 0.118], facecolor="white")
        ax_k.set_xticks([]); ax_k.set_yticks([])
        for spn in ax_k.spines.values(): spn.set_color("#E2E8F0")
        ax_k.axhline(0.96, color=c, linewidth=3.5)
        ax_k.set_xlim(0, 1); ax_k.set_ylim(0, 1)
        ax_k.text(0.07, 0.77, t, fontsize=8.0, color="#475569", fontweight="bold")
        ax_k.text(0.07, 0.44, v, fontsize=14.8, color=c, fontweight="bold")
        ax_k.text(0.07, 0.15, s, fontsize=6.9, color="#64748B")

    # 24-hour CM
    ax1 = fig.add_axes([0.055, 0.40, 0.39, 0.30], facecolor="white")
    hrs = hr["hour_ist"].values
    vals = hr["cm_per_order_pre_refund_inr"].fillna(0).values
    cols = ["#B91C1C" if (h < 4 and v < 0) else ("#CBD5E1" if h in (4, 5) else "#15803D") for h, v in zip(hrs, vals)]
    ax1.bar(hrs, vals, color=cols, width=0.78)
    ax1.axhline(0, color="#0F1E3A", linewidth=0.9)
    ax1.set_xticks(range(0, 24, 2))
    ax1.set_title("24-Hour CM / Order (IST, Pre-Refund)", fontsize=10, fontweight="bold", color="#0F1E3A", pad=7)
    ax1.set_ylabel("₹ / Order", fontsize=8.5)
    ax1.grid(axis="y", color="#E2E8F0", linewidth=0.6); ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    # City Night CM
    ax2 = fig.add_axes([0.505, 0.40, 0.23, 0.30], facecolor="white")
    ncs = nc.sort_values("cm_per_order_pre_refund_inr")
    y = np.arange(len(ncs))
    ax2.barh(y - 0.17, ncs["cm_per_order_pre_refund_inr"], height=0.33, color="#B91C1C", label="Pre-Refund")
    ax2.barh(y + 0.17, ncs["cm_per_order_refund_margin_adj_inr"], height=0.33, color="#FCA5A5", label="Ref.-Adj.")
    ax2.axvline(0, color="#0F1E3A", linewidth=0.9)
    ax2.set_yticks(y); ax2.set_yticklabels(ncs["segment"], fontsize=8.5)
    ax2.set_xlim(-66, 4)
    ax2.set_title("City Night CM / Order (₹)", fontsize=10, fontweight="bold", color="#0F1E3A", pad=7)
    ax2.legend(loc="upper left", fontsize=7.2, frameon=True)
    ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)

    # Night Cost Breakdown
    ax3 = fig.add_axes([0.78, 0.40, 0.195, 0.30], facecolor="white")
    cn = cb[cb["segment"] == "Night"]
    cn = cn[cn["cost_component"] != "Total Costs"].sort_values("total_cost_inr", ascending=False)
    ax3.bar(["Store\n(51.9%)", "Rider\n(42.9%)", "Pkg\n(5.2%)"], cn["total_cost_inr"].values / 1e6,
            color=["#D97706", "#0F1E3A", "#64748B"], width=0.58)
    for i, v in enumerate(cn["total_cost_inr"].values / 1e6):
        ax3.text(i, v + 0.05, f"₹{v:.2f}M", ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax3.set_ylim(0, 2.55)
    ax3.set_title("Night Cost Mix (₹3.97M)", fontsize=10, fontweight="bold", color="#0F1E3A", pad=7)
    ax3.spines["top"].set_visible(False); ax3.spines["right"].set_visible(False)

    # Store-night profitability (16 stores)
    ax4 = fig.add_axes([0.055, 0.07, 0.56, 0.255], facecolor="white")
    sps = sp.sort_values("cm_per_order_pre_refund_inr", ascending=False)
    scols = ["#15803D" if v >= 0 else "#B91C1C" for v in sps["cm_per_order_pre_refund_inr"]]
    ax4.bar(sps["store_id"], sps["cm_per_order_pre_refund_inr"], color=scols, width=0.68)
    ax4.axhline(0, color="#0F1E3A", linewidth=0.9)
    ax4.tick_params(axis="x", rotation=40, labelsize=7.5)
    ax4.set_title("Store-Level Night CM / Order (16 Night-Enabled Stores — Only SBEN01 +₹0.25 Pre-Refund!)",
                  fontsize=9.8, fontweight="bold", color="#0F1E3A", pad=7)
    ax4.set_ylabel("₹ / Order", fontsize=8.5)
    ax4.grid(axis="y", color="#E2E8F0", linewidth=0.6); ax4.set_axisbelow(True)
    ax4.spines["top"].set_visible(False); ax4.spines["right"].set_visible(False)

    # Actual vs Break-even Orders / Store-Night by City
    ax5 = fig.add_axes([0.67, 0.07, 0.305, 0.255], facecolor="white")
    nc_avg = nc.copy()
    nc_avg["avg_ord_sn"] = nc_avg["delivered_orders"] / (4 * 56)
    nc_avg = nc_avg.sort_values("avg_ord_sn", ascending=True)
    ax5.barh(nc_avg["segment"], nc_avg["avg_ord_sn"], color="#1E40AF", height=0.52, label="Actual Avg/Night")
    ax5.axvline(be_orders, color="#B91C1C", linestyle="--", linewidth=2, label=f"Break-even ({be_orders:.1f})")
    for i, v in enumerate(nc_avg["avg_ord_sn"]):
        ax5.text(v + 0.7, i, f"{v:.1f}", va="center", fontsize=8, fontweight="bold", color="#0F1E3A")
    ax5.set_xlim(0, 56)
    ax5.set_title("Actual vs Break-Even / Store-Night", fontsize=10, fontweight="bold", color="#0F1E3A", pad=7)
    ax5.legend(loc="lower right", fontsize=7.2, frameon=True)
    ax5.spines["top"].set_visible(False); ax5.spines["right"].set_visible(False)

    fig.text(0.02, 0.012,
             "Source: Zippto Night Owl M2 outputs. Preview mirrors dashboard/Zippto_Night_Owl.pbip Page 2 (Night Unit Economics).",
             fontsize=7.6, color="#64748B")
    out = FIGURES_DIR / "page2_night_unit_econ_preview.png"
    fig.savefig(out, dpi=180, facecolor="#F3F4F6")
    plt.close(fig)
    return {
        "night_orders": n_night,
        "cm_pre_po": round(cm_pre, 2),
        "cm_ra_po": round(cm_ra, 2),
        "cm_total": round(cm_tot, 2),
        "rider_po": rider_po,
        "pkg_po": pkg_po,
        "store_po": round(store_po, 2),
        "breakeven_orders": round(be_orders, 2),
    }


def main():
    added = append_page2_measures()
    build_page2_pbir()
    kpis = render_page2_preview()
    print(f"Page 2 added cleanly! New inline measures: {added}")
    print("Page 2 verified KPIs:", kpis)


if __name__ == "__main__":
    main()
