"""
Add Page 4 - City & Customer Insights (PBIR) + Page 4 Inline Measures (TMDL)
Project: Zippto Night Owl - Are Late-Night Orders Making or Losing Money?

IMPORTANT:
  - Leaves Pages 1, 2, and 3 100% UNTOUCHED.
  - Leaves all 70 existing measures in _Measures.tmdl UNTOUCHED.
  - Leaves M1-M4 outputs 100% UNTOUCHED.
  - Uses inline DAX syntax after '=' with NO '//' comments in TMDL.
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

PAGE4_ID = "page_city_customer"


def lid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"zippto-night-owl.{seed}"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Append ONLY New Page 4 Inline Measures to _Measures.tmdl
# ---------------------------------------------------------------------------
def append_page4_measures() -> int:
    tmdl_path = SM_TABLES / "_Measures.tmdl"
    text = tmdl_path.read_text(encoding="utf-8")

    # Idempotency via unique measure anchor (no '//' comments in TMDL!)
    anchor = "\tmeasure 'P4 Day-Only Customers' ="
    if anchor in text:
        idx = text.index(anchor)
        end_idx = text.index("\tcolumn _Dummy", idx)
        text = text[:idx] + text[end_idx:]

    def msr(name: str, expr: str, fmt: str | None = None, folder: str = "07_Page4_CityCustomers") -> str:
        lines = [f"\tmeasure '{name}' = {expr}"]
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tdisplayFolder: {folder}")
        lines.append(f"\t\tlineageTag: {lid(f'measure.p4.{name}')}")
        lines.append("")
        return "\n".join(lines)

    new_measures = [
        ("P4 Day-Only Customers",
         'COUNTROWS(FILTER(VALUES(Dim_Customers[customer_id]), CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Day") > 0 && CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Night") = 0))',
         "#,##0"),
        ("P4 Night-Only Customers",
         'COUNTROWS(FILTER(VALUES(Dim_Customers[customer_id]), CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Night") > 0 && CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Day") = 0))',
         "#,##0"),
        ("P4 Both-Period Customers",
         'COUNTROWS(FILTER(VALUES(Dim_Customers[customer_id]), CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Day") > 0 && CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Night") > 0))',
         "#,##0"),
        ("P4 Inactive Customers",
         'COUNTROWS(FILTER(VALUES(Dim_Customers[customer_id]), CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour)) = 0))',
         "#,##0"),
        ("P4 Freq 1 Night Order",
         'COUNTROWS(FILTER(VALUES(Dim_Customers[customer_id]), CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Night") = 1))',
         "#,##0"),
        ("P4 Freq 2-3 Night Orders",
         'COUNTROWS(FILTER(VALUES(Dim_Customers[customer_id]), VAR n = CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Night") RETURN n >= 2 && n <= 3))',
         "#,##0"),
        ("P4 Freq 4-5 Night Orders",
         'COUNTROWS(FILTER(VALUES(Dim_Customers[customer_id]), VAR n = CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Night") RETURN n >= 4 && n <= 5))',
         "#,##0"),
        ("P4 Freq 6+ Night Orders",
         'COUNTROWS(FILTER(VALUES(Dim_Customers[customer_id]), CALCULATE([Total Delivered Orders], REMOVEFILTERS(Dim_Hour), Dim_Hour[hour_band] = "Night") >= 6))',
         "#,##0"),
        ("P4 Best City (Net GMV)",
         'MAXX(TOPN(1, ALLSELECTED(Dim_City[city]), [Net GMV (INR)], DESC), Dim_City[city])',
         None),
        ("P4 Worst Night City",
         'MAXX(TOPN(1, ALLSELECTED(Dim_City[city]), [Night CM / Order (Pre-Refund, INR)], ASC), Dim_City[city])',
         None),
    ]

    block = "\n" + "\n".join(msr(*m) for m in new_measures) + "\n"
    insert_at = text.index("\tcolumn _Dummy")
    updated = text[:insert_at] + block + text[insert_at:]
    tmdl_path.write_text(updated, encoding="utf-8")
    return len(new_measures)


# ---------------------------------------------------------------------------
# 2. PBIR Helpers & Page 4 Layout (1280 x 720, CFO Theme)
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
                 vtype: str, query_state: dict, objects: dict | None = None) -> None:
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
    write_json(vdir / name / "visual.json", doc)


def build_page4_pbir() -> None:
    write_json(RPT_PAGES / "pages.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [
            "page_exec_overview",
            "page_night_unit_econ",
            "page_experiment_analysis",
            PAGE4_ID,
        ],
        "activePageName": PAGE4_ID,
    })

    pdir = RPT_PAGES / PAGE4_ID
    write_json(pdir / "page.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.0.0/schema.json",
        "name": PAGE4_ID,
        "displayName": "City & Customer Insights",
        "displayOption": "FitToPage",
        "height": 720,
        "width": 1280,
    })

    vdir = pdir / "visuals"

    # Header Banner
    write_json(vdir / "p4_hdr" / "visual.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.1.0/schema.json",
        "name": "p4_hdr",
        "position": {"x": 16, "y": 8, "z": 100, "height": 42, "width": 1248, "tabOrder": 100},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [{
                    "properties": {
                        "paragraphs": [{
                            "textRuns": [{
                                "value": "ZIPPTO NIGHT OWL  |  City & Customer Insights — Uniform ~85–86% Night Repeat Rate; Volume Drives City Losses",
                                "textStyle": {"fontFamily": "Segoe UI Semibold", "fontSize": "14.5pt", "color": "#0F1E3A", "fontWeight": "bold"},
                            }]
                        }]
                    }
                }]
            },
        },
    })

    # Row 1: 4 Interactive Slicers (y=54, h=50)
    slicers = [
        ("p4_slc_city", "Dim_City", "city", "City"),
        ("p4_slc_period", "Dim_Date", "Period_Label", "Period (Select W9-W16)"),
        ("p4_slc_week", "Dim_Date", "Week_Label", "Week"),
        ("p4_slc_band", "Dim_Hour", "hour_band", "Day / Night"),
    ]
    sw = 304; sgap = 10.6
    for i, (vid, ent, prop, title) in enumerate(slicers):
        _make_visual(
            vdir, vid, x=round(16 + i * (sw + sgap), 1), y=54, w=sw, h=50, z=200 + i * 10,
            vtype="slicer",
            query_state={"Values": {"projections": [_fc(ent, prop)]}},
            objects=_title(title),
        )

    # Row 2: 6 KPI Cards (y=112, h=76)
    kpis = [
        ("p4_kpi_best", "P4 Best City (Net GMV)", "Best City (Net GMV)"),
        ("p4_kpi_worst", "P4 Worst Night City", "Worst Night City"),
        ("p4_kpi_gmv", "Net GMV (INR)", "Net GMV (₹)"),
        ("p4_kpi_both", "P4 Both-Period Customers", "Both Day & Night Users"),
        ("p4_kpi_nonly", "P4 Night-Only Customers", "Night-Only Users"),
        ("p4_kpi_rep", "Night Repeat Rate %", "Night Repeat Rate (%)"),
    ]
    kw = 200; kgap = 9.6
    for i, (vid, mname, title) in enumerate(kpis):
        _make_visual(
            vdir, vid, x=round(16 + i * (kw + kgap), 1), y=112, w=kw, h=76, z=300 + i * 10,
            vtype="card",
            query_state={"Values": {"projections": [_fm(mname)]}},
            objects=_title(title),
        )

    # Row 3 (y=198, h=248): Day vs Night Orders by City | City Scorecard Table | Overall vs Night CM/Order
    _make_visual(
        vdir, "p4_cht_dn_city", x=16, y=198, w=344, h=248, z=400,
        vtype="columnChart",
        query_state={
            "Category": {"projections": [_fc("Dim_City", "city")]},
            "Y": {"projections": [_fm("Day Orders"), _fm("Night Orders")]},
        },
        objects=_title("Day vs Night Orders by City"),
    )

    _make_visual(
        vdir, "p4_tbl_city", x=372, y=198, w=536, h=248, z=410,
        vtype="tableEx",
        query_state={
            "Values": {"projections": [
                _fc("Dim_City", "city"),
                _fm("Total Delivered Orders"),
                _fm("Net GMV (INR)"),
                _fm("AOV (INR)"),
                _fm("Refund Rate %"),
                _fm("Full CM per Order (INR)"),
                _fm("Night CM / Order (Pre-Refund, INR)"),
                _fm("Night Repeat Rate %"),
            ]},
        },
        objects=_title("City Performance Scorecard (All 4 Cities)"),
    )

    _make_visual(
        vdir, "p4_cht_cm_city", x=920, y=198, w=344, h=248, z=420,
        vtype="clusteredBarChart",
        query_state={
            "Category": {"projections": [_fc("Dim_City", "city")]},
            "Y": {"projections": [
                _fm("Full CM per Order (INR)"),
                _fm("Night CM / Order (Pre-Refund, INR)"),
            ]},
        },
        objects=_title("City CM / Order: Overall vs Night (₹)"),
    )

    # Row 4 (y=456, h=252): Customer Activity Segments | Night Ordering Frequency Buckets
    _make_visual(
        vdir, "p4_cht_seg", x=16, y=456, w=618, h=252, z=430,
        vtype="clusteredBarChart",
        query_state={
            "Y": {"projections": [
                _fm("P4 Day-Only Customers"),
                _fm("P4 Both-Period Customers"),
                _fm("P4 Inactive Customers"),
                _fm("P4 Night-Only Customers"),
            ]},
        },
        objects=_title("Customer Activity Segmentation (All 42,000 Customers)"),
    )

    _make_visual(
        vdir, "p4_cht_freq", x=646, y=456, w=618, h=252, z=440,
        vtype="clusteredColumnChart",
        query_state={
            "Y": {"projections": [
                _fm("P4 Freq 1 Night Order"),
                _fm("P4 Freq 2-3 Night Orders"),
                _fm("P4 Freq 4-5 Night Orders"),
                _fm("P4 Freq 6+ Night Orders"),
            ]},
        },
        objects=_title("Night Ordering Frequency Distribution (8,968 Night Customers)"),
    )


# ---------------------------------------------------------------------------
# 3. Render Verified Python Preview PNG for Page 4
# ---------------------------------------------------------------------------
def render_page4_preview() -> dict:
    oc = pd.read_csv(PROJECT_ROOT / "data" / "cleaned" / "orders_cleaned.csv")
    rc = pd.read_csv(PROJECT_ROOT / "data" / "cleaned" / "refunds_cleaned.csv")
    cu = pd.read_csv(PROJECT_ROOT / "data" / "raw" / "customers.csv")
    c_ue = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "city_unit_economics.csv").set_index("segment")
    nc_ue = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "night_city_unit_economics.csv").set_index("segment")

    sl = oc[oc["is_since_launch"] == True]
    sln = sl[sl["is_night_ist"] == True]
    day_c = set(sl[~sl["is_night_ist"]]["customer_id"])
    night_c = set(sln["customer_id"])
    both_n = len(day_c & night_c)
    donly_n = len(day_c - night_c)
    nonly_n = len(night_c - day_c)
    inact_n = len(set(cu["customer_id"]) - (day_c | night_c))
    assert both_n + donly_n + nonly_n + inact_n == 42000

    ncnt = sln.groupby("customer_id").size()
    fb = [int((ncnt == 1).sum()), int(((ncnt >= 2) & (ncnt <= 3)).sum()),
          int(((ncnt >= 4) & (ncnt <= 5)).sum()), int((ncnt >= 6).sum())]
    assert sum(fb) == 8968

    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    day_ord = [int(sl[(sl["city"] == c) & (~sl["is_night_ist"])].shape[0]) for c in cities]
    ngt_ord = [int(sl[(sl["city"] == c) & (sl["is_night_ist"])].shape[0]) for c in cities]
    ov_cm = [float(c_ue.loc[c, "cm_per_order_pre_refund_inr"]) for c in cities]
    nt_cm = [float(nc_ue.loc[c, "cm_per_order_pre_refund_inr"]) for c in cities]

    fig = plt.figure(figsize=(14.4, 8.2), facecolor="#F3F4F6")
    ax_hdr = fig.add_axes([0.02, 0.905, 0.96, 0.075], facecolor="#0F1E3A")
    ax_hdr.set_xticks([]); ax_hdr.set_yticks([])
    for spn in ax_hdr.spines.values(): spn.set_visible(False)
    ax_hdr.text(0.015, 0.62, "ZIPPTO NIGHT OWL  |  PAGE 4 — CITY & CUSTOMER INSIGHTS",
                color="white", fontsize=15.5, fontweight="bold", va="center")
    ax_hdr.text(0.015, 0.23, "Since Launch (28 Sep–22 Nov 2026)  •  Night Repeat Rate Is Uniform (~85–86%) Across All 4 Cities; Lower Store Volume Drives Night Losses",
                color="#BFDBFE", fontsize=8.5, va="center")
    ax_hdr.text(0.985, 0.5, "Best: Bengaluru (₹32.12M)\nWorst Night: Hyderabad (−₹52.14)", color="#E2E8F0",
                fontsize=8.2, ha="right", va="center", fontweight="bold")

    kpis = [
        ("Best City (Net GMV)", "Bengaluru", "₹32.12M | Night −₹1.77/ord", "#15803D"),
        ("Worst Night City", "Hyderabad", "−₹52.14/ord (4 stores)", "#B91C1C"),
        ("Total Net GMV", "₹95.12M", "₹95,121,024.41 exact", "#0F1E3A"),
        ("Both-Period Users", f"{both_n:,}", "18.43% of 42,000", "#1E40AF"),
        ("Night-Only Users", f"{nonly_n:,}", "2.92% of 42,000", "#0F1E3A"),
        ("Night Repeat Rate", "85.72%", "BLR 86% | MUM 86% | HYD 85%", "#1E40AF"),
    ]
    cw = 0.153; cgap = 0.0084
    for i, (t, v, s, c) in enumerate(kpis):
        ax_k = fig.add_axes([0.02 + i * (cw + cgap), 0.76, cw, 0.118], facecolor="white")
        ax_k.set_xticks([]); ax_k.set_yticks([])
        for spn in ax_k.spines.values(): spn.set_color("#E2E8F0")
        ax_k.axhline(0.96, color=c, linewidth=3.5)
        ax_k.set_xlim(0, 1); ax_k.set_ylim(0, 1)
        ax_k.text(0.07, 0.77, t, fontsize=7.9, color="#475569", fontweight="bold")
        ax_k.text(0.07, 0.44, v, fontsize=14.4, color=c, fontweight="bold")
        ax_k.text(0.07, 0.15, s, fontsize=6.8, color="#64748B")

    # Stacked Day vs Night Orders
    ax1 = fig.add_axes([0.055, 0.405, 0.275, 0.295], facecolor="white")
    ax1.bar(cities, [d/1e3 for d in day_ord], color="#1E40AF", width=0.58, label="Day")
    ax1.bar(cities, [n/1e3 for n in ngt_ord], bottom=[d/1e3 for d in day_ord], color="#0F1E3A", width=0.58, label="Night")
    for i, (d, n) in enumerate(zip(day_ord, ngt_ord)):
        ax1.text(i, (d+n)/1e3 + 1.2, f"{(d+n)/1e3:.1f}K", ha="center", fontsize=7.5, fontweight="bold")
    ax1.set_ylim(0, 68)
    ax1.set_ylabel("Orders (K)", fontsize=8.5)
    ax1.set_title("Day vs Night Orders by City", fontsize=9.8, fontweight="bold", color="#0F1E3A", pad=7)
    ax1.legend(loc="upper right", fontsize=7.3, frameon=True)
    ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    # City Scorecard Table
    ax2 = fig.add_axes([0.355, 0.405, 0.34, 0.295], facecolor="white")
    ax2.set_xticks([]); ax2.set_yticks([])
    for spn in ax2.spines.values(): spn.set_color("#E2E8F0")
    ax2.set_title("City Performance Scorecard (Since Launch)", fontsize=9.8, fontweight="bold", color="#0F1E3A", pad=7)
    tbl_rows = []
    for c in cities:
        rep_sub = sln[sln["city"] == c].groupby("customer_id").size()
        tbl_rows.append([
            c, f"{int(c_ue.loc[c,'delivered_orders']):,}",
            f"₹{c_ue.loc[c,'net_gmv_inr']/1e6:.2f}M",
            f"₹{c_ue.loc[c,'aov_inr']:.0f}",
            f"+₹{c_ue.loc[c,'cm_per_order_pre_refund_inr']:.1f}",
            f"−₹{abs(nc_ue.loc[c,'cm_per_order_pre_refund_inr']):.2f}",
            f"{(rep_sub>=2).mean()*100:.1f}%",
        ])
    t = ax2.table(cellText=tbl_rows,
                  colLabels=["City", "Orders", "Net GMV", "AOV", "All CM", "Night CM", "Repeat"],
                  loc="center", cellLoc="center")
    t.auto_set_font_size(False); t.set_fontsize(7.3); t.scale(1, 2.0)
    for (ri, ci), cell in t.get_celld().items():
        if ri == 0:
            cell.set_facecolor("#0F1E3A"); cell.get_text().set_color("white"); cell.get_text().set_fontweight("bold")
        elif ci == 5:
            cell.set_facecolor("#FEE2E2"); cell.get_text().set_color("#991B1B"); cell.get_text().set_fontweight("bold")
        elif ci == 4:
            cell.set_facecolor("#ECFDF5"); cell.get_text().set_color("#166534")
        cell.set_edgecolor("#CBD5E1")

    # Overall vs Night CM / Order
    ax3 = fig.add_axes([0.745, 0.405, 0.23, 0.295], facecolor="white")
    y = np.arange(4)
    ax3.barh(y - 0.17, ov_cm, height=0.33, color="#15803D", label="Overall CM/Ord")
    ax3.barh(y + 0.17, nt_cm, height=0.33, color="#B91C1C", label="Night CM/Ord")
    ax3.axvline(0, color="#0F1E3A", linewidth=0.9)
    ax3.set_yticks(y); ax3.set_yticklabels(cities, fontsize=8.3)
    ax3.set_xlim(-68, 96)
    ax3.set_title("Overall vs Night CM / Order (₹)", fontsize=9.8, fontweight="bold", color="#0F1E3A", pad=7)
    ax3.legend(loc="lower right", fontsize=7.0, frameon=True)
    ax3.spines["top"].set_visible(False); ax3.spines["right"].set_visible(False)

    # Customer Activity Segments
    ax4 = fig.add_axes([0.095, 0.07, 0.39, 0.26], facecolor="white")
    seg_lbl = ["Night-Only", "Inactive (0 ord)", "Both Day & Night", "Day-Only"]
    seg_val = [nonly_n, inact_n, both_n, donly_n]
    seg_col = ["#0F1E3A", "#94A3B8", "#1E40AF", "#60A5FA"]
    bars4 = ax4.barh(seg_lbl, seg_val, color=seg_col, height=0.56)
    for r in bars4:
        v = int(r.get_width())
        ax4.text(v + 450, r.get_y() + r.get_height()/2, f"{v:,} ({v/42000*100:.1f}%)",
                 va="center", fontsize=8.0, fontweight="bold", color="#0F1E3A")
    ax4.set_xlim(0, 36500)
    ax4.set_title("Customer Activity Segmentation (All 42,000 Customers)", fontsize=10, fontweight="bold", color="#0F1E3A", pad=7)
    ax4.spines["top"].set_visible(False); ax4.spines["right"].set_visible(False)

    # Night Ordering Frequency Buckets
    ax5 = fig.add_axes([0.555, 0.07, 0.42, 0.26], facecolor="white")
    flbl = ["1 Order\n(One-time)", "2–3 Orders\n(Regular)", "4–5 Orders\n(Frequent)", "6+ Orders\n(Power)"]
    fcol = ["#94A3B8", "#60A5FA", "#1E40AF", "#0F1E3A"]
    bars5 = ax5.bar(flbl, fb, color=fcol, width=0.56)
    for r in bars5:
        v = int(r.get_height())
        ax5.text(r.get_x() + r.get_width()/2, v + 90, f"{v:,}\n({v/8968*100:.1f}%)",
                 ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#0F1E3A")
    ax5.set_ylim(0, 5050)
    ax5.set_title("Night Ordering Frequency Buckets (8,968 Active Night Users)", fontsize=10, fontweight="bold", color="#0F1E3A", pad=7)
    ax5.spines["top"].set_visible(False); ax5.spines["right"].set_visible(False)

    fig.text(0.02, 0.012,
             "Source: Zippto Night Owl M1–M3 outputs. Preview mirrors dashboard/Zippto_Night_Owl.pbip Page 4 (City & Customer Insights).",
             fontsize=7.5, color="#64748B")
    out = FIGURES_DIR / "page4_city_customer_preview.png"
    fig.savefig(out, dpi=180, facecolor="#F3F4F6")
    plt.close(fig)
    return {
        "both_period": both_n, "day_only": donly_n, "night_only": nonly_n, "inactive": inact_n,
        "freq_buckets": fb,
    }


def main():
    added = append_page4_measures()
    build_page4_pbir()
    summary = render_page4_preview()
    print(f"Page 4 added cleanly! New inline measures: {added}")
    print("Page 4 verified benchmarks:", summary)


if __name__ == "__main__":
    main()
