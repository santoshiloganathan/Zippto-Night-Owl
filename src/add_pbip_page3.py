"""
Add Page 3 - Experiment Analysis (PBIR) + Page 3 Inline Measures (TMDL)
Project: Zippto Night Owl - Are Late-Night Orders Making or Losing Money?

IMPORTANT:
  - Leaves Page 1 (page_exec_overview/) and Page 2 (page_night_unit_econ/) 100% UNTOUCHED.
  - Leaves all 59 existing Page 1 & Page 2 measures in _Measures.tmdl UNTOUCHED.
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

PAGE3_ID = "page_experiment_analysis"


def lid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"zippto-night-owl.{seed}"))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Append ONLY New Page 3 Inline Measures to _Measures.tmdl
# ---------------------------------------------------------------------------
def append_page3_measures() -> int:
    tmdl_path = SM_TABLES / "_Measures.tmdl"
    text = tmdl_path.read_text(encoding="utf-8")

    # Idempotency check using unique measure anchor (no '//' comments in TMDL!)
    anchor = "\tmeasure 'P3 Assigned Users (FD)' ="
    if anchor in text:
        idx = text.index(anchor)
        end_idx = text.index("\tcolumn _Dummy", idx)
        text = text[:idx] + text[end_idx:]

    def msr(name: str, expr: str, fmt: str | None = None, folder: str = "06_Page3_Experiment") -> str:
        lines = [f"\tmeasure '{name}' = {expr}"]
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tdisplayFolder: {folder}")
        lines.append(f"\t\tlineageTag: {lid(f'measure.p3.{name}')}")
        lines.append("")
        return "\n".join(lines)

    new_measures = [
        ("P3 Assigned Users (FD)",
         'CALCULATE([Assigned Customers], Dim_Customers[experiment_group] = "free_delivery")',
         "#,##0"),
        ("P3 Assigned Users (Ctrl)",
         'CALCULATE([Assigned Customers], Dim_Customers[experiment_group] = "control")',
         "#,##0"),
        ("P3 Night Orders / User (FD)",
         'CALCULATE([Night Orders per Assigned Customer], Dim_Customers[experiment_group] = "free_delivery")',
         "0.0000"),
        ("P3 Night Orders / User (Ctrl)",
         'CALCULATE([Night Orders per Assigned Customer], Dim_Customers[experiment_group] = "control")',
         "0.0000"),
        ("P3 Var CM / User (FD, INR)",
         'CALCULATE([Variable CM per Assigned Customer (INR)], Dim_Customers[experiment_group] = "free_delivery")',
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("P3 Var CM / User (Ctrl, INR)",
         'CALCULATE([Variable CM per Assigned Customer (INR)], Dim_Customers[experiment_group] = "control")',
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("P3 Var CM Diff / User (INR)",
         "[P3 Var CM / User (FD, INR)] - [P3 Var CM / User (Ctrl, INR)]",
         "+₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("P3 Var CM RefAdj / User (INR)",
         'DIVIDE(CALCULATE([Variable CM Refund-Adj (INR)], Dim_Hour[hour_band] = "Night"), [Assigned Customers], 0)',
         "₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("P3 Var CM RefAdj Diff / User (INR)",
         'CALCULATE([P3 Var CM RefAdj / User (INR)], Dim_Customers[experiment_group] = "free_delivery") - CALCULATE([P3 Var CM RefAdj / User (INR)], Dim_Customers[experiment_group] = "control")',
         "+₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("P3 Incr. Var Profit Impact (INR)",
         "[P3 Var CM Diff / User (INR)] * [P3 Assigned Users (FD)]",
         "+₹#,##0.00;-₹#,##0.00;₹0.00"),
        ("P3 Observed Order Lift %",
         "DIVIDE([P3 Night Orders / User (FD)], [P3 Night Orders / User (Ctrl)], 1) - 1",
         "+0.00%;-0.00%;0.00%"),
    ]

    block = "\n" + "\n".join(msr(*m) for m in new_measures) + "\n"
    insert_at = text.index("\tcolumn _Dummy")
    updated = text[:insert_at] + block + text[insert_at:]
    tmdl_path.write_text(updated, encoding="utf-8")
    return len(new_measures)


# ---------------------------------------------------------------------------
# 2. PBIR Helpers & Page 3 Layout (1280 x 720, CFO Theme)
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


def build_page3_pbir() -> None:
    write_json(RPT_PAGES / "pages.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": ["page_exec_overview", "page_night_unit_econ", PAGE3_ID],
        "activePageName": PAGE3_ID,
    })

    pdir = RPT_PAGES / PAGE3_ID
    write_json(pdir / "page.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.0.0/schema.json",
        "name": PAGE3_ID,
        "displayName": "Experiment Analysis",
        "displayOption": "FitToPage",
        "height": 720,
        "width": 1280,
    })

    vdir = pdir / "visuals"

    # Header Banner + Governance Note
    write_json(vdir / "p3_hdr" / "visual.json", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.1.0/schema.json",
        "name": "p3_hdr",
        "position": {"x": 16, "y": 8, "z": 100, "height": 42, "width": 1248, "tabOrder": 100},
        "visual": {
            "visualType": "textbox",
            "objects": {
                "general": [{
                    "properties": {
                        "paragraphs": [{
                            "textRuns": [{
                                "value": "ZIPPTO NIGHT OWL  |  Experiment Analysis — Free Delivery vs Control (Causal Var CM excl. ₹2.06M Fixed Store Cost)",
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
        ("p3_slc_city", "Dim_City", "city", "City"),
        ("p3_slc_period", "Dim_Date", "Period_Label", "Period (Select W9-W16)"),
        ("p3_slc_week", "Dim_Date", "Week_Label", "Week"),
        ("p3_slc_exp", "Dim_Customers", "experiment_group", "Experiment Group"),
    ]
    sw = 304; sgap = 10.6
    for i, (vid, ent, prop, title) in enumerate(slicers):
        _make_visual(
            vdir, vid, x=round(16 + i * (sw + sgap), 1), y=54, w=sw, h=50, z=200 + i * 10,
            vtype="slicer",
            query_state={"Values": {"projections": [_fc(ent, prop)]}},
            objects=_title(title),
        )

    # Row 2: 6 KPI Cards (y=112, h=78)
    kpis = [
        ("p3_kpi_assigned", "Assigned Customers", "Assigned Users (42K)"),
        ("p3_kpi_conv_u", "Active Night Customers", "Converted Night Users"),
        ("p3_kpi_conv_r", "Night Conversion Rate %", "Conv. Rate % (p=0.38 NS)"),
        ("p3_kpi_lift", "P3 Observed Order Lift %", "ITT Order Lift (p=1.2e-10)"),
        ("p3_kpi_vcmd", "P3 Var CM Diff / User (INR)", "Causal Var CM Diff/User"),
        ("p3_kpi_profit", "P3 Incr. Var Profit Impact (INR)", "Incr. Var Profit Impact"),
    ]
    kw = 200; kgap = 9.6
    for i, (vid, mname, title) in enumerate(kpis):
        _make_visual(
            vdir, vid, x=round(16 + i * (kw + kgap), 1), y=112, w=kw, h=78, z=300 + i * 10,
            vtype="card",
            query_state={"Values": {"projections": [_fm(mname)]}},
            objects=_title(title),
        )

    # Row 3 (y=200, h=246): 3 Core Charts
    _make_visual(
        vdir, "p3_cht_wk_rate", x=16, y=200, w=424, h=246, z=400,
        vtype="lineChart",
        query_state={
            "Category": {"projections": [_fc("Dim_Date", "Week_Label")]},
            "Series": {"projections": [_fc("Dim_Customers", "experiment_group")]},
            "Y": {"projections": [_fm("Night Orders per Assigned Customer")]},
        },
        objects=_title("Weekly Night Orders / User (FD vs Ctrl)"),
    )

    _make_visual(
        vdir, "p3_cht_wk_lift", x=452, y=200, w=396, h=246, z=410,
        vtype="clusteredColumnChart",
        query_state={
            "Category": {"projections": [_fc("Dim_Date", "Week_Label")]},
            "Y": {"projections": [_fm("P3 Observed Order Lift %")]},
        },
        objects=_title("Weekly Order Lift % (Novelty: -4.26 pp/wk)"),
    )

    _make_visual(
        vdir, "p3_cht_margin", x=860, y=200, w=404, h=246, z=420,
        vtype="clusteredColumnChart",
        query_state={
            "Category": {"projections": [_fc("Dim_Customers", "experiment_group")]},
            "Y": {"projections": [
                _fm("Variable CM per Assigned Customer (INR)"),
                _fm("P3 Var CM RefAdj / User (INR)"),
            ]},
        },
        objects=_title("Causal Var CM / Assigned User (₹)"),
    )

    # Row 4 (y=456, h=252): Verified Statistical Tests Table | SRM & Balance Table
    _make_visual(
        vdir, "p3_tbl_tests", x=16, y=456, w=768, h=252, z=430,
        vtype="tableEx",
        query_state={
            "Values": {"projections": [
                _fc("Ref_Experiment_Tests", "metric"),
                _fc("Ref_Experiment_Tests", "free_delivery"),
                _fc("Ref_Experiment_Tests", "control"),
                _fc("Ref_Experiment_Tests", "abs_diff"),
                _fc("Ref_Experiment_Tests", "rel_lift_pct"),
                _fc("Ref_Experiment_Tests", "ci_95_low"),
                _fc("Ref_Experiment_Tests", "ci_95_high"),
                _fc("Ref_Experiment_Tests", "p_value"),
                _fc("Ref_Experiment_Tests", "significant_5pct"),
            ]},
        },
        objects=_title("Verified M4 Statistical Tests, 95% CIs & Significance (Pooled W9-W16, B=5,000)"),
    )

    _make_visual(
        vdir, "p3_tbl_balance", x=796, y=456, w=468, h=252, z=440,
        vtype="tableEx",
        query_state={
            "Values": {"projections": [
                _fc("Ref_Experiment_Balance", "check"),
                _fc("Ref_Experiment_Balance", "free_delivery_value"),
                _fc("Ref_Experiment_Balance", "control_value"),
                _fc("Ref_Experiment_Balance", "p_value"),
                _fc("Ref_Experiment_Balance", "status"),
            ]},
        },
        objects=_title("SRM & Balance Checks (No SRM: p=0.3389)"),
    )


# ---------------------------------------------------------------------------
# 3. Render Verified Python Preview PNG for Page 3
# ---------------------------------------------------------------------------
def render_page3_preview() -> dict:
    gs = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "experiment_group_summary.csv").set_index("experiment_group")
    wk = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "experiment_weekly_trends.csv")
    ts = pd.read_csv(PROJECT_ROOT / "outputs" / "tables" / "experiment_statistical_tests.csv")

    n_fd = int(gs.loc["free_delivery", "assigned_users"])
    n_ct = int(gs.loc["control", "assigned_users"])
    r_fd = float(gs.loc["free_delivery", "night_orders_per_assigned_user"])
    r_ct = float(gs.loc["control", "night_orders_per_assigned_user"])
    lift = (r_fd / r_ct - 1) * 100
    vcm_fd = float(gs.loc["free_delivery", "var_cm_pre_refund_per_user_inr"])
    vcm_ct = float(gs.loc["control", "var_cm_pre_refund_per_user_inr"])
    vcm_diff = vcm_fd - vcm_ct
    incr_profit = vcm_diff * n_fd

    assert n_fd + n_ct == 42000
    assert abs(lift - 14.85) < 0.02
    assert abs(vcm_diff - (-12.48)) < 0.01
    assert abs(incr_profit - (-263246.08)) < 5.0

    fig = plt.figure(figsize=(14.4, 8.2), facecolor="#F3F4F6")
    ax_hdr = fig.add_axes([0.02, 0.905, 0.96, 0.075], facecolor="#0F1E3A")
    ax_hdr.set_xticks([]); ax_hdr.set_yticks([])
    for spn in ax_hdr.spines.values(): spn.set_visible(False)
    ax_hdr.text(0.015, 0.62, "ZIPPTO NIGHT OWL  |  PAGE 3 — EXPERIMENT ANALYSIS (FREE DELIVERY vs CONTROL)",
                color="white", fontsize=14.8, fontweight="bold", va="center")
    ax_hdr.text(0.015, 0.23, "Weeks 9–16 (28 Sep–22 Nov 2026)  •  Causal Metric = Variable CM / Assigned User (Excl. Descriptive ₹2.06M Fixed Store Cost)",
                color="#BFDBFE", fontsize=8.6, va="center")
    ax_hdr.text(0.985, 0.5, "No SRM (p = 0.3389)\nLift Decays −4.26 pp/wk", color="#FCA5A5",
                fontsize=8.3, ha="right", va="center", fontweight="bold")

    kpis = [
        ("Assigned Users", "42,000", "FD 21,098 | Ctrl 20,902", "#0F1E3A"),
        ("Converted Users", "8,968", "FD 4,542 | Ctrl 4,426", "#1E40AF"),
        ("Conversion Rate", "21.35%", "FD 21.5% vs 21.2% (NS)", "#64748B"),
        ("ITT Order Lift", f"+{lift:.2f}%", "p=1.20e−10 (SIG)", "#15803D"),
        ("Var CM Diff / User", f"−₹{abs(vcm_diff):.2f}", "FD ₹27.82 vs ₹40.30 (SIG)", "#B91C1C"),
        ("Incr. Var Profit", f"−₹{abs(incr_profit)/1e3:.1f}K", "Ref.-adj: −₹268.7K", "#B91C1C"),
    ]
    cw = 0.153; cgap = 0.0084
    for i, (t, v, s, c) in enumerate(kpis):
        ax_k = fig.add_axes([0.02 + i * (cw + cgap), 0.76, cw, 0.118], facecolor="white")
        ax_k.set_xticks([]); ax_k.set_yticks([])
        for spn in ax_k.spines.values(): spn.set_color("#E2E8F0")
        ax_k.axhline(0.96, color=c, linewidth=3.5)
        ax_k.set_xlim(0, 1); ax_k.set_ylim(0, 1)
        ax_k.text(0.07, 0.77, t, fontsize=8.0, color="#475569", fontweight="bold")
        ax_k.text(0.07, 0.44, v, fontsize=14.6, color=c, fontweight="bold")
        ax_k.text(0.07, 0.15, s, fontsize=6.8, color="#64748B")

    # Weekly Orders / User
    ax1 = fig.add_axes([0.055, 0.41, 0.30, 0.29], facecolor="white")
    wks = [f"W{w}" for w in wk["week_num"]]
    ax1.plot(wks, wk["orders_per_user_treatment"], marker="o", color="#D97706", linewidth=2.2, label="free_delivery")
    ax1.plot(wks, wk["orders_per_user_control"], marker="s", color="#0F1E3A", linewidth=2.2, label="control")
    ax1.set_title("Weekly Night Orders / User", fontsize=10, fontweight="bold", color="#0F1E3A", pad=7)
    ax1.legend(loc="upper right", fontsize=7.5, frameon=True)
    ax1.grid(axis="y", color="#E2E8F0", linewidth=0.6); ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    # Weekly Lift %
    ax2 = fig.add_axes([0.395, 0.41, 0.275, 0.29], facecolor="white")
    lv = wk["orders_lift_pct"].values
    lcols = ["#15803D" if v >= 0 else "#B91C1C" for v in lv]
    ax2.bar(wks, lv, color=lcols, width=0.58)
    ax2.axhline(0, color="#0F1E3A", linewidth=0.9)
    for i, v in enumerate(lv):
        ax2.text(i, v + (1.2 if v >= 0 else -1.6), f"{v:+.1f}%", ha="center",
                 va="bottom" if v >= 0 else "top", fontsize=6.5, fontweight="bold")
    ax2.set_ylim(-8, 45)
    ax2.set_title("Weekly Lift % (p=0.0022 decay)", fontsize=10, fontweight="bold", color="#0F1E3A", pad=7)
    ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)

    # Causal Variable CM / User
    ax3 = fig.add_axes([0.715, 0.41, 0.26, 0.29], facecolor="white")
    x = np.arange(2); w = 0.34
    pre = [gs.loc["control", "var_cm_pre_refund_per_user_inr"], gs.loc["free_delivery", "var_cm_pre_refund_per_user_inr"]]
    ra = [gs.loc["control", "var_cm_refund_adj_per_user_inr"], gs.loc["free_delivery", "var_cm_refund_adj_per_user_inr"]]
    ax3.bar(x - w/2, pre, width=w, color="#1E40AF", label="Pre-Refund")
    ax3.bar(x + w/2, ra, width=w, color="#93C5FD", label="Ref.-Adj. 22%")
    for i in range(2):
        ax3.text(i - w/2, pre[i] + 1.0, f"₹{pre[i]:.1f}", ha="center", fontsize=7.5, fontweight="bold")
        ax3.text(i + w/2, ra[i] + 1.0, f"₹{ra[i]:.1f}", ha="center", fontsize=7.5)
    ax3.set_xticks(x); ax3.set_xticklabels(["control", "free_delivery"])
    ax3.set_ylim(0, 48)
    ax3.set_title("Causal Var CM / User (₹)", fontsize=10, fontweight="bold", color="#0F1E3A", pad=7)
    ax3.legend(loc="upper right", fontsize=7.3, frameon=True)
    ax3.spines["top"].set_visible(False); ax3.spines["right"].set_visible(False)

    # Summary Table Panel (Significance & 95% CIs)
    ax4 = fig.add_axes([0.02, 0.055, 0.96, 0.28], facecolor="white")
    ax4.set_xticks([]); ax4.set_yticks([])
    for spn in ax4.spines.values(): spn.set_color("#E2E8F0")
    ax4.set_title("Verified M4 Customer-Level Statistical Tests (Green = Significant p<0.05  |  Grey = Not Significant)",
                  fontsize=9.8, fontweight="bold", color="#0F1E3A", pad=6, loc="left")
    rows_show = ts.iloc[[0, 1, 2, 3, 5, 6, 9]].copy()
    tbl_data = []
    cell_colors = []
    for _, r in rows_show.iterrows():
        sig = "SIG (p<0.05)" if r["significant_5pct"] else "Not Sig."
        tbl_data.append([
            str(r["metric"]), f"{r['free_delivery']}", f"{r['control']}",
            f"{r['abs_diff']:+}", f"[{r['ci_95_low']}, {r['ci_95_high']}]",
            f"{r['p_value']:.3g}", sig,
        ])
        bg = "#ECFDF5" if r["significant_5pct"] else "#F1F5F9"
        cell_colors.append(["white"] * 6 + [bg])
    tbl = ax4.table(
        cellText=tbl_data,
        colLabels=["Metric", "free_delivery", "control", "Diff", "95% CI", "p-value", "Result"],
        cellColours=cell_colors,
        loc="center", cellLoc="center",
        colWidths=[0.28, 0.11, 0.10, 0.09, 0.20, 0.09, 0.11],
    )
    tbl.auto_set_font_size(False); tbl.set_fontsize(7.6); tbl.scale(1, 1.55)
    for (ri, ci), cell in tbl.get_celld().items():
        if ri == 0:
            cell.set_facecolor("#0F1E3A")
            cell.get_text().set_color("white")
            cell.get_text().set_fontweight("bold")
        cell.set_edgecolor("#CBD5E1")

    fig.text(0.02, 0.012,
             "Source: Zippto Night Owl M4 outputs. Preview mirrors dashboard/Zippto_Night_Owl.pbip Page 3 (Experiment Analysis). W16 lift = −0.03% (approx 95% CI [−7.50%, +7.44%]).",
             fontsize=7.5, color="#64748B")
    out = FIGURES_DIR / "page3_experiment_analysis_preview.png"
    fig.savefig(out, dpi=180, facecolor="#F3F4F6")
    plt.close(fig)
    return {
        "assigned_total": n_fd + n_ct,
        "lift_pct": round(lift, 2),
        "var_cm_diff_per_user": round(vcm_diff, 4),
        "incr_var_profit_inr": round(incr_profit, 2),
    }


def main():
    added = append_page3_measures()
    build_page3_pbir()
    kpis = render_page3_preview()
    print(f"Page 3 added cleanly! New inline measures: {added}")
    print("Page 3 verified KPIs:", kpis)


if __name__ == "__main__":
    main()
