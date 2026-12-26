"""
Generate polished ONE-PAGE CFO Decision Memo PDF (reports/cfo_decision_memo.pdf)
Uses ReportLab + bundled DejaVuSans TTF for crisp ₹ (INR) and − (minus) glyphs.
Asserts output PDF is STRICTLY 1 page.
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
TABLES_DIR = PROJECT_ROOT / "outputs" / "tables"
SCRATCH_CHART = REPORTS_DIR / "_memo_chart_tmp.png"
OUT_PDF = REPORTS_DIR / "cfo_decision_memo.pdf"

# Register DejaVuSans TTF from Matplotlib (guaranteed ₹ and − glyph support)
TTF_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DV", str(TTF_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DV-Bold", str(TTF_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DV-Oblique", str(TTF_DIR / "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-Bold", italic="DV-Oblique", boldItalic="DV-Bold")

# Executive CFO Palette
NAVY = colors.HexColor("#0F1E3A")
ROYAL = colors.HexColor("#1E40AF")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
BG_LIGHT = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
RED = colors.HexColor("#B91C1C")
RED_BG = colors.HexColor("#FEF2F2")
GREEN = colors.HexColor("#15803D")
GREEN_BG = colors.HexColor("#F0FDF4")
AMBER = colors.HexColor("#B45309")
WHITE = colors.white


def build_mini_charts() -> Path:
    """Create a crisp dual-panel visual: (A) Novelty Decay W9-W16 & (B) City Volume vs ₹25 Break-Even."""
    wk = pd.read_csv(TABLES_DIR / "experiment_weekly_trends.csv")
    nc = pd.read_csv(TABLES_DIR / "night_city_unit_economics.csv")
    gs = pd.read_csv(TABLES_DIR / "experiment_group_summary.csv").set_index("experiment_group")
    be_ctrl = 2300.0 / float(gs.loc["control", "var_cm_pre_refund_per_order_inr"])
    be_fd = 2300.0 / float(gs.loc["free_delivery", "var_cm_pre_refund_per_order_inr"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.6, 1.85), gridspec_kw={"width_ratios": [1.18, 1.0]})
    fig.patch.set_facecolor("white")

    # Panel A: Weekly Lift % Decay
    wks = [f"W{w}" for w in wk["week_num"]]
    lv = wk["orders_lift_pct"].values
    cols = ["#1E40AF" if v > 0 else "#B91C1C" for v in lv]
    ax1.bar(wks, lv, color=cols, width=0.58, zorder=2)
    ax1.axhline(0, color="#0F1E3A", linewidth=0.8)
    for i, v in enumerate(lv):
        ax1.text(i, v + (1.6 if v >= 0 else -2.2), f"{v:+.1f}%", ha="center",
                 va="bottom" if v >= 0 else "top", fontsize=6.0, fontweight="bold", color="#0F1E3A")
    ax1.set_ylim(-10, 47)
    ax1.set_title("A. Weekly Order Lift % — Novelty Decay (p = 0.0022)", fontsize=7.6,
                  fontweight="bold", color="#0F1E3A", pad=4)
    ax1.tick_params(labelsize=6.6)
    ax1.grid(axis="y", color="#E2E8F0", linewidth=0.5); ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    # Panel B: Actual Orders/Store-Night vs ₹25 Fee Break-Even
    nc_s = nc.copy()
    nc_s["avg_sn"] = nc_s["delivered_orders"] / (4 * 56)
    nc_s = nc_s.sort_values("avg_sn", ascending=True)
    bcols = ["#15803D" if v >= be_ctrl else "#B91C1C" for v in nc_s["avg_sn"]]
    ax2.barh(nc_s["segment"], nc_s["avg_sn"], color=bcols, height=0.55, zorder=2)
    ax2.axvline(be_ctrl, color="#15803D", linestyle="--", linewidth=1.3, label=f"₹25 Fee BE ({be_ctrl:.1f})")
    ax2.axvline(be_fd, color="#B91C1C", linestyle=":", linewidth=1.2, label=f"₹0 Fee BE ({be_fd:.1f})")
    for i, v in enumerate(nc_s["avg_sn"]):
        ax2.text(v + 0.9, i, f"{v:.1f}", va="center", fontsize=6.4, fontweight="bold", color="#0F1E3A")
    ax2.set_xlim(0, 72)
    ax2.set_title("B. Orders / Store-Night vs Break-Even", fontsize=7.6,
                  fontweight="bold", color="#0F1E3A", pad=4)
    ax2.tick_params(labelsize=6.6)
    ax2.legend(loc="lower right", fontsize=5.6, frameon=True)
    ax2.grid(axis="x", color="#E2E8F0", linewidth=0.5); ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)

    plt.tight_layout(pad=0.6, w_pad=1.6)
    fig.savefig(SCRATCH_CHART, dpi=240, facecolor="white")
    plt.close(fig)
    return SCRATCH_CHART


def draw_para(c, html: str, x: float, y_top: float, width: float, style: ParagraphStyle) -> float:
    p = Paragraph(html, style)
    _, h = p.wrap(width, 500)
    p.drawOn(c, x, y_top - h)
    return h


def build_pdf() -> None:
    chart_path = build_mini_charts()
    W, H = A4  # 210 x 297 mm
    M = 11 * mm
    CW = W - 2 * M

    c = canvas.Canvas(str(OUT_PDF), pagesize=A4)
    c.setTitle("Zippto Night Owl — CFO Decision Memo")
    c.setAuthor("Zippto Data Analytics Team")

    # Styles
    s_body = ParagraphStyle("b", fontName="DV", fontSize=7.05, leading=9.8, textColor=SLATE)
    s_small = ParagraphStyle("s", fontName="DV", fontSize=6.75, leading=9.2, textColor=SLATE)
    s_hdr_b = ParagraphStyle("hb", fontName="DV-Bold", fontSize=7.4, leading=9.6, textColor=NAVY)
    s_dec = ParagraphStyle("dec", fontName="DV-Bold", fontSize=7.8, leading=10.6, textColor=colors.HexColor("#7F1D1D"))
    s_th = ParagraphStyle("th", fontName="DV-Bold", fontSize=6.3, leading=8.0, textColor=NAVY, alignment=1)
    s_td = ParagraphStyle("td", fontName="DV", fontSize=6.3, leading=8.1, textColor=SLATE)
    s_td_c = ParagraphStyle("tdc", fontName="DV", fontSize=6.3, leading=8.1, textColor=SLATE, alignment=1)
    s_td_b = ParagraphStyle("tdb", fontName="DV-Bold", fontSize=6.3, leading=8.1, textColor=colors.HexColor("#14532D"))
    s_td_bc = ParagraphStyle("tdbc", fontName="DV-Bold", fontSize=6.3, leading=8.1, textColor=colors.HexColor("#14532D"), alignment=1)

    # 1. Top Dark Navy Header Band
    band_h = 21.0 * mm
    c.setFillColor(NAVY)
    c.rect(0, H - band_h, W, band_h, fill=1, stroke=0)
    c.setFillColor(ROYAL)
    c.rect(0, H - band_h - 1.3 * mm, W, 1.3 * mm, fill=1, stroke=0)

    c.setFillColor(WHITE)
    c.setFont("DV-Bold", 12.2)
    c.drawString(M, H - 8.0 * mm, "ZIPPTO NIGHT OWL  |  CFO DECISION MEMORANDUM")
    c.setFont("DV", 7.1)
    c.setFillColor(colors.HexColor("#BFDBFE"))
    c.drawString(M, H - 12.8 * mm, "TO: Chief Financial Officer   •   FROM: Data Analytics & BI Team   •   DATE: 25 Dec 2026")
    c.setFont("DV", 6.0)
    c.setFillColor(colors.HexColor("#CBD5E1"))
    c.drawString(M, H - 17.4 * mm, "316,981 delivered orders (3 Aug–22 Nov 2026)  •  173,726 post-launch  •  42,000 experiment users  •  M1–M5 reconciled")

    c.setFillColor(colors.HexColor("#FEF2F2"))
    c.roundRect(W - M - 39 * mm, H - 15.8 * mm, 39 * mm, 10.8 * mm, 2 * mm, fill=1, stroke=0)
    c.setFillColor(RED)
    c.setFont("DV-Bold", 6.6)
    c.drawCentredString(W - M - 19.5 * mm, H - 9.4 * mm, "RECOMMENDATION")
    c.setFont("DV-Bold", 7.7)
    c.drawCentredString(W - M - 19.5 * mm, H - 13.7 * mm, "STOP FREE DELIVERY")

    y = H - band_h - 4.4 * mm

    # 2. Executive Decision Callout Box (auto-sized height so text NEVER clips!)
    dec_p = Paragraph(
        "<b>EXECUTIVE DECISION:</b> Immediately <b>stop blanket free delivery (₹0 fee)</b> for midnight–4:00 AM IST orders and "
        "<b>restore the ₹25 night delivery fee</b>. Retain night operations in <b>Bengaluru &amp; Mumbai</b> (already above break-even at ₹25), "
        "and <b>consolidate under-utilized night stores in Gurugram &amp; Hyderabad</b>.",
        s_dec,
    )
    _, dec_h = dec_p.wrap(CW - 8 * mm, 200)
    box_h = dec_h + 5.2 * mm
    c.setFillColor(RED_BG)
    c.setStrokeColor(RED)
    c.setLineWidth(0.9)
    c.roundRect(M, y - box_h, CW, box_h, 1.5 * mm, fill=1, stroke=1)
    c.setFillColor(RED)
    c.rect(M, y - box_h, 2.3 * mm, box_h, fill=1, stroke=0)
    dec_p.drawOn(c, M + 4.8 * mm, y - box_h + 2.6 * mm)
    y -= (box_h + 4.2 * mm)

    # 3. 4-Card KPI Strip
    kpis = [
        ("NIGHT CM / ORDER", "−₹21.52", "Total: −₹631,513 (Ref.-adj: −₹24.36)", RED),
        ("BIGGEST NIGHT COST", "₹70.23 / ord", "Fixed store: ₹2.06M (51.93%)", AMBER),
        ("CAUSAL VAR CM / USER", "−₹12.48 (−31%)", "−₹263,246 lost on 21,098 FD users", RED),
        ("W16 LIFT (DECAY)", "−0.03%", "Slope: −4.26 pp/wk (p = 0.0022)", ROYAL),
    ]
    kw = (CW - 9 * mm) / 4.0
    kh = 14.2 * mm
    for i, (lbl, val, sub, col) in enumerate(kpis):
        kx = M + i * (kw + 3 * mm)
        c.setFillColor(BG_LIGHT)
        c.setStrokeColor(BORDER)
        c.setLineWidth(0.5)
        c.roundRect(kx, y - kh, kw, kh, 1.5 * mm, fill=1, stroke=1)
        c.setFillColor(col)
        c.rect(kx, y - 1.3 * mm, kw, 1.3 * mm, fill=1, stroke=0)
        c.setFillColor(MUTED)
        c.setFont("DV-Bold", 5.8)
        c.drawString(kx + 2.8 * mm, y - 4.5 * mm, lbl)
        c.setFillColor(col)
        c.setFont("DV-Bold", 10.6)
        c.drawString(kx + 2.8 * mm, y - 9.4 * mm, val)
        c.setFillColor(SLATE)
        c.setFont("DV", 5.6)
        c.drawString(kx + 2.8 * mm, y - 12.6 * mm, sub)
    y -= (kh + 4.0 * mm)

    # 4. Three Evidence-Backed Findings
    c.setFillColor(NAVY)
    c.rect(M, y - 4.6 * mm, CW, 4.6 * mm, fill=1, stroke=0)
    c.setFillColor(WHITE)
    c.setFont("DV-Bold", 7.4)
    c.drawString(M + 2.5 * mm, y - 3.3 * mm, "THREE EVIDENCE-BACKED FINDINGS (RECONCILED M1–M5)")
    y -= 6.0 * mm

    findings = [
        ("1. Night Delivery Loses Money — Fixed Store Overhead & Low-Density Cities Drive 83.8% of Losses (M2, M3)",
         "Night orders (29,343; 16.89% of post-launch volume) lost <b>−₹21.52/order pre-refund</b> (−₹631,513.43; <b>−₹24.36/order</b> refund-adj. at 22% margin) vs <b>+₹97.17/order (+₹14.03M)</b> by day. "
         "Fixed store cost (₹2,300 × 896 store-nights = <b>₹2,060,800; ₹70.23/order</b>) exceeds rider pay (₹58.00) and packaging (₹7.00). "
         "All 4 cities lose money despite uniformly strong repeat rate (<b>84.7%–86.0%</b>; overall <b>85.72%</b>). <b>Gurugram (−₹50.65/ord, −₹265.4K) and Hyderabad (−₹52.14/ord, −₹263.9K)</b> generate 83.8% of total night losses due to low nightly volume (23.4 &amp; 22.6 orders/store-night vs 45.0 BLR &amp; 40.1 MUM)."),
        ("2. Free Delivery Destroys Causal Variable Margin Without Driving New Conversion or Bigger Baskets (M4)",
         "<b>Statistically significant (p &lt; 0.05):</b> Cumulative ITT lift = <b>+14.85%</b> (0.7467 vs 0.6501 night orders/assigned user; 95% CI [+0.0678, +0.1262], bootstrap <b>p = 1.20e−10</b>; separate rank-based Mann–Whitney U <b>p = 0.016</b>). "
         "Causal <b>Variable CM per assigned user</b> (excl. shared fixed store cost) fell <b>−₹12.48 (−30.96%</b>, ₹27.82 vs ₹40.30; 95% CI [−₹14.15, −₹10.81], <b>p &lt; 0.0001</b>) — <b>−₹263,246.08</b> pre-refund (−₹268,664.04 ref.-adj.) lost across 21,098 treatment users. Per-order Variable CM dropped <b>−₹24.73</b> (₹37.26 vs ₹61.99). "
         "<b>NOT significant (p ≥ 0.05):</b> Conversion (+0.35 pp, 21.53% vs 21.18%, <b>p = 0.377</b>), AOV (+₹0.99, ₹475.54 vs ₹474.54, <b>p = 0.702</b>), Refund rate (−0.03 pp, <b>p = 0.869</b>), Day-order frequency (+0.95%, <b>p = 0.275</b>)."),
        ("3. Severe Novelty Decay Prevents Free Delivery from Approaching Break-Even (M2, M4)",
         "Weekly relative lift decayed at <b>−4.26 pp/week</b> (R² = 0.8145, <b>p = 0.0022</b>), plunging from <b>+36.57% in W9</b> (approx. 95% CI [+28.0%, +45.1%]) to <b>−0.03% in W16</b> (approx. 95% CI <b>[−7.50%, +7.44%]</b>, Welch p = 0.994). "
         "<i>While W16 alone is not proof of zero effect, even its +7.44% upper bound is ~9× below break-even.</i> Weekly Variable CM loss worsened monotonically from <b>−₹0.77/user (W9)</b> to <b>−₹2.17/user (W16)</b> (p = 0.0041)."),
    ]
    for title, body in findings:
        h1 = draw_para(c, title, M + 1.5 * mm, y, CW - 3 * mm, s_hdr_b)
        y -= (h1 + 0.5 * mm)
        h2 = draw_para(c, body, M + 2.5 * mm, y, CW - 4 * mm, s_body)
        y -= (h2 + 2.8 * mm)

    # 5. Embedded Dual Visual Chart (Novelty + Store-Night Break-Even)
    img_h = 44.5 * mm
    c.setStrokeColor(BORDER)
    c.setLineWidth(0.5)
    c.rect(M, y - img_h, CW, img_h, fill=0, stroke=1)
    c.drawImage(str(chart_path), M + 1.5 * mm, y - img_h + 0.8 * mm, width=CW - 3 * mm, height=img_h - 1.6 * mm, preserveAspectRatio=True, anchor="c")
    y -= (img_h + 3.6 * mm)

    # 6. Financial Impact & Break-Even Table
    c.setFillColor(NAVY)
    c.rect(M, y - 4.6 * mm, CW, 4.6 * mm, fill=1, stroke=0)
    c.setFillColor(WHITE)
    c.setFont("DV-Bold", 7.4)
    c.drawString(M + 2.5 * mm, y - 3.3 * mm, "FINANCIAL IMPACT & STORE-NIGHT BREAK-EVEN SCENARIOS (₹2,300 FIXED COST / STORE-NIGHT)")
    y -= 5.2 * mm

    tbl_data = [
        [Paragraph("Pricing Scenario", s_th),
         Paragraph("Var. CM / Order<br/>(Pre-Ref | Ref.-Adj.)", s_th),
         Paragraph("Store-Night BE*<br/>(Pre-Ref | Ref.-Adj.)", s_th),
         Paragraph("Cities Above Break-Even<br/>at Current Volume", s_th),
         Paragraph("Key Financial Implication", s_th)],
        [Paragraph("Blanket Free Delivery (₹0)", s_td),
         Paragraph("₹37.26 | ₹34.43", s_td_c),
         Paragraph("61.7 | 66.8 ord/nt", s_td_c),
         Paragraph("None (all 4 cities lose)", s_td),
         Paragraph("Needs +66.4% lift vs +14.85% actual", s_td)],
        [Paragraph("Blended Actual (50/50 Split)", s_td),
         Paragraph("₹48.71 | ₹45.87", s_td_c),
         Paragraph("47.2 | 50.1 ord/nt", s_td_c),
         Paragraph("None (only SBEN01 +₹0.25)", s_td),
         Paragraph("Current −₹631.5K loss over 8 wks", s_td)],
        [Paragraph("Restore ₹25 Fee (Control)", s_td_b),
         Paragraph("₹61.99 | ₹59.13", s_td_bc),
         Paragraph("37.1 | 38.9 ord/nt", s_td_bc),
         Paragraph("Bengaluru (45.0) &amp; Mumbai (40.1)", s_td_b),
         Paragraph("Near breakeven (−₹8.31/ord); cuts loss sharply", s_td_b)],
    ]
    tbl = Table(tbl_data, colWidths=[CW * 0.215, CW * 0.165, CW * 0.165, CW * 0.22, CW * 0.235])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BG_LIGHT),
        ("BACKGROUND", (0, 1), (-1, 1), RED_BG),
        ("BACKGROUND", (0, 3), (-1, 3), GREEN_BG),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.45, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3.4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.4),
    ]))
    tw, th = tbl.wrapOn(c, CW, 100)
    tbl.drawOn(c, M, y - th)
    y -= (th + 1.8 * mm)
    draw_para(c, "<i>*Break-even = ₹2,300 ÷ Variable CM/order. Fixed store cost allocation by experiment group is descriptive only; causal evaluation relies solely on Variable CM/user.</i>",
              M, y, CW, ParagraphStyle("fn", fontName="DV-Oblique", fontSize=5.7, leading=7.0, textColor=MUTED))
    y -= 5.0 * mm

    # 7. Two-Column Bottom Block: Risks & Limitations | 90-Day Action Plan
    col_gap = 4.5 * mm
    col_w = (CW - col_gap) / 2.0

    # Left header
    c.setFillColor(NAVY)
    c.rect(M, y - 4.4 * mm, col_w, 4.4 * mm, fill=1, stroke=0)
    c.setFillColor(WHITE); c.setFont("DV-Bold", 7.0)
    c.drawString(M + 2.2 * mm, y - 3.1 * mm, "RISKS, LIMITATIONS & ASSUMPTIONS")

    # Right header
    rx = M + col_w + col_gap
    c.setFillColor(ROYAL)
    c.rect(rx, y - 4.4 * mm, col_w, 4.4 * mm, fill=1, stroke=0)
    c.setFillColor(WHITE); c.setFont("DV-Bold", 7.0)
    c.drawString(rx + 2.2 * mm, y - 3.1 * mm, "90-DAY ACTION PLAN")

    y_col = y - 6.0 * mm
    risks_html = (
        "• <b>Unobserved fee ladder:</b> Only ₹0 vs ₹25 tested over 8 wks; intermediate fees or ₹600+ thresholds and post-rollback churn are untested.<br/>"
        "• <b>Baseline diffs (small):</b> No SRM (p = 0.3389), balanced city/freq/AOV; minor diffs in pre-active (+1.05 pp, p = 0.0017) &amp; signup date (SMD = +0.026). Audit randomisation hash before next test.<br/>"
        "• <b>Refund &amp; scope limits:</b> 22% goods margin assumed; 100% unrecovered refund sensitivity puts Night CM at −₹34.44/ord. 8,661 cancelled orders excluded per official rules.<br/>"
        "• <b>Night quality gap:</b> Night refund rate (2.72%) is 50% above Day (1.81%) despite 80.31% SLA attainment (15-min SLA vs 10-min Day)."
    )
    actions_html = (
        "<b>1. Immediate (Week 1) — Restore ₹25 Fee:</b> End blanket free delivery at night across all 4 cities. Captures ~₹263K/8-wk variable loss on the treatment half and lifts BLR &amp; MUM above break-even.<br/>"
        "<b>2. Weeks 2–6 — Right-Size GUR &amp; HYD:</b> Consolidate from 4 stores to 2 high-density hub stores per city (doubling orders/hub from ~23 to ~45/night; slashing store cost/order from ~₹100 to ~₹51). Audit night pick-pack errors to close the 2.72% vs 1.81% refund gap.<br/>"
        "<b>3. Weeks 7–12 — Test Threshold Pricing:</b> Run a clean A/B test on free delivery <i>only above ₹600–₹700 AOV</i> (post-hash audit) over 8+ weeks, tracking causal Variable CM/user."
    )
    hr = draw_para(c, risks_html, M + 1.0 * mm, y_col, col_w - 2 * mm, s_small)
    ha = draw_para(c, actions_html, rx + 1.0 * mm, y_col, col_w - 2 * mm, s_small)

    # Bottom footer line
    c.setStrokeColor(BORDER)
    c.setLineWidth(0.5)
    c.line(M, 10.5 * mm, W - M, 10.5 * mm)
    c.setFillColor(MUTED)
    c.setFont("DV", 5.8)
    c.drawString(M, 7.2 * mm, "Zippto Night Owl  •  Source: Verified M1–M5 Reports & Power BI Dashboard  •  Page 1 of 1  •  Confidential Executive Memo")
    c.drawRightString(W - M, 7.2 * mm, "25 December 2026  •  M6 Deliverable")

    c.showPage()
    c.save()

    # Cleanup temp chart PNG
    if SCRATCH_CHART.exists():
        SCRATCH_CHART.unlink()

    # Verify strictly 1 page
    raw_pdf = OUT_PDF.read_bytes()
    n_pages = raw_pdf.count(b"/Type /Page") - raw_pdf.count(b"/Type /Pages")
    assert n_pages == 1, f"Expected strictly 1 page, got {n_pages}!"
    print(f"PDF generated cleanly: {OUT_PDF} ({len(raw_pdf):,} bytes, {n_pages} page exact!)")


if __name__ == "__main__":
    build_pdf()
