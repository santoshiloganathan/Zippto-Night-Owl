"""
Generate polished M7 AI Judgment & Verification Report PDF
Output: reports/ai_judgment_report.pdf
Uses ReportLab + Matplotlib bundled DejaVuSans TTF for crisp ₹ and − glyphs.
Leaves M1-M6 outputs and Power BI dashboard untouched.
"""

from pathlib import Path
import matplotlib
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = PROJECT_ROOT / "reports" / "ai_judgment_report.pdf"

TTF_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DV", str(TTF_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DV-Bold", str(TTF_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DV-Oblique", str(TTF_DIR / "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-Bold", italic="DV-Oblique", boldItalic="DV-Bold")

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
BLUE_BG = colors.HexColor("#EFF6FF")
WHITE = colors.white


def draw_header_footer(canvas, doc):
    W, H = A4
    canvas.saveState()
    if doc.page == 1:
        canvas.setFillColor(NAVY)
        canvas.rect(0, H - 22 * mm, W, 22 * mm, fill=1, stroke=0)
        canvas.setFillColor(ROYAL)
        canvas.rect(0, H - 23.3 * mm, W, 1.3 * mm, fill=1, stroke=0)
        canvas.setFillColor(WHITE)
        canvas.setFont("DV-Bold", 13.0)
        canvas.drawString(14 * mm, H - 9.0 * mm, "ZIPPTO NIGHT OWL  |  M7: AI JUDGMENT & VERIFICATION REPORT")
        canvas.setFont("DV", 7.4)
        canvas.setFillColor(colors.HexColor("#BFDBFE"))
        canvas.drawString(14 * mm, H - 14.2 * mm, "Documenting AI Assistance, Verification Controls, One Actual Mistake & Correction, and Human Oversight")
        canvas.setFont("DV", 6.5)
        canvas.setFillColor(colors.HexColor("#CBD5E1"))
        canvas.drawString(14 * mm, H - 18.7 * mm, "Date: 25 December 2026   •   Covers Milestones M1–M6   •   Strictly Actual Project Evidence Only")
    else:
        canvas.setFillColor(NAVY)
        canvas.rect(0, H - 11 * mm, W, 11 * mm, fill=1, stroke=0)
        canvas.setFillColor(WHITE)
        canvas.setFont("DV-Bold", 7.5)
        canvas.drawString(14 * mm, H - 7.0 * mm, "ZIPPTO NIGHT OWL  |  M7: AI JUDGMENT & VERIFICATION REPORT")
        canvas.setFont("DV", 6.8)
        canvas.setFillColor(colors.HexColor("#BFDBFE"))
        canvas.drawRightString(W - 14 * mm, H - 7.0 * mm, "25 December 2026")

    # Footer
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(14 * mm, 12 * mm, W - 14 * mm, 12 * mm)
    canvas.setFillColor(MUTED)
    canvas.setFont("DV", 6.3)
    canvas.drawString(14 * mm, 8.2 * mm, "Zippto Night Owl — M7 Deliverable  •  Evidence sourced strictly from verified project scripts, logs, and reports")
    canvas.drawRightString(W - 14 * mm, 8.2 * mm, f"Page {doc.page}")
    canvas.restoreState()


def sec_banner(title: str, cw: float, bg=NAVY) -> Table:
    st = ParagraphStyle("sb", fontName="DV-Bold", fontSize=8.4, leading=10.5, textColor=WHITE)
    t = Table([[Paragraph(title, st)]], colWidths=[cw])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def build_pdf():
    W, H = A4
    margin = 14 * mm
    cw = W - 2 * margin

    doc = SimpleDocTemplate(
        str(OUT_PDF), pagesize=A4,
        leftMargin=margin, rightMargin=margin,
        topMargin=28 * mm, bottomMargin=16 * mm,
        title="Zippto Night Owl — M7 AI Judgment Report",
        author="Zippto Data Analytics Team",
    )

    s_body = ParagraphStyle("b", fontName="DV", fontSize=7.55, leading=10.8, textColor=SLATE, spaceAfter=4)
    s_th = ParagraphStyle("th", fontName="DV-Bold", fontSize=6.9, leading=8.8, textColor=WHITE)
    s_td = ParagraphStyle("td", fontName="DV", fontSize=6.75, leading=8.9, textColor=SLATE)
    s_td_b = ParagraphStyle("tdb", fontName="DV-Bold", fontSize=6.75, leading=8.9, textColor=NAVY)
    s_box = ParagraphStyle("bx", fontName="DV", fontSize=7.3, leading=10.4, textColor=colors.HexColor("#7F1D1D"))
    s_ok = ParagraphStyle("ok", fontName="DV", fontSize=7.3, leading=10.4, textColor=colors.HexColor("#14532D"))

    story = []

    # 1. Where AI Helped
    story.append(sec_banner("1. WHERE AI HELPED ACROSS MILESTONES M1–M6", cw))
    story.append(Spacer(1, 2.2 * mm))
    t1_data = [
        [Paragraph("Milestone", s_th), Paragraph("Area", s_th), Paragraph("Actual AI Assistance", s_th), Paragraph("Verified Output", s_th)],
        [Paragraph("M1", s_td_b), Paragraph("Data Quality", s_td), Paragraph("Built exact &amp; cross-system duplicate detection, 5 empirical UTC-vs-IST checks, −R refund linkage, test-order filtering, and row reconciliation.", s_td), Paragraph("src/data_cleaning.py, data/cleaned/*.csv, M1 report", s_td)],
        [Paragraph("M2", s_td_b), Paragraph("Unit Economics", s_td), Paragraph("Implemented cost_sheet.json formula, 16×56=896 store-night grid, original-order refund attribution, and Matplotlib/Seaborn charts.", s_td), Paragraph("src/unit_economics.py, 8 CSVs, 2 PNGs, M2 report", s_td)],
        [Paragraph("M3", s_td_b), Paragraph("MySQL 8.4 SQL", s_td), Paragraph("Authored schema.sql (utf8mb4_bin collation fix), load_data.sql, Q1–Q12 SQL, and credential-safe PyMySQL runner reading gitignored .env.", s_td), Paragraph("zippto_night_owl (11 tables), m3_answers/validation.csv", s_td)],
        [Paragraph("M4", s_td_b), Paragraph("Experiment Stats", s_td), Paragraph("Coded SRM χ², balance checks, customer-level bootstrap (B=5,000, seed=42), Welch t, Mann–Whitney U, margin bridge, and novelty OLS.", s_td), Paragraph("src/experiment_analysis.py, 5 CSVs, 3 PNGs, M4 report", s_td)],
        [Paragraph("M5", s_td_b), Paragraph("Power BI (PBIP)", s_td), Paragraph("Designed 12-table star schema, 80 inline DAX measures, CFO theme JSON, and 4 PBIR pages via reproducible Python generators.", s_td), Paragraph("Zippto_Night_Owl.pbip, 4 pages, README &amp; DAX docs", s_td)],
        [Paragraph("M6", s_td_b), Paragraph("CFO Memo", s_td), Paragraph("Synthesized verified M1–M5 results into a strictly one-page executive memo and polished ReportLab PDF with embedded dual chart.", s_td), Paragraph("cfo_decision_memo.md &amp; .pdf (1 page exact)", s_td)],
    ]
    t1 = Table(t1_data, colWidths=[cw * 0.105, cw * 0.16, cw * 0.465, cw * 0.27])
    t1.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ROYAL),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, BG_LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
    ]))
    story.append(t1)
    story.append(Spacer(1, 5 * mm))

    # 2. How AI Outputs Were Verified
    story.append(sec_banner("2. HOW AI OUTPUTS WERE VERIFIED (8 INDEPENDENT CONTROL LAYERS)", cw))
    story.append(Spacer(1, 2.2 * mm))
    checks = [
        ("Row-count reconciliation (M1):", "340,249 raw − 3,702 duplicates − 900 test − 10,005 refunds − 8,661 cancelled = <b>316,981 delivered</b>. Re-asserted independently from saved CSVs."),
        ("Duplicate, city, timezone &amp; refund validation (M1):", "0 true business conflicts across 3,702 duplicate pairs; 0 city mismatches vs stores/riders/customers; 102,224 raw UTC rows verified by 5 checks; 10,005/10,005 refunds linked 1:1 with 0 orphans."),
        ("SQL vs Python cross-comparison (M3):", "All 11 MySQL 8.4.9 tables matched source CSV row counts exactly. All 12 queries passed in <i>m3_validation.csv</i> (e.g. Q1 316,981; Q2 ₹95,121,024.41; Q6 −₹21.52 / +₹97.17; Q11 102,224 vs raw CSV scan)."),
        ("Contribution margin reconciliation (M2):", "Complete 16×56=896 store-night grid (0 zero-order nights); fixed cost ₹2,060,800.00 (variance ₹0.00); packaging ₹1,216,082.00; Day+Night = Total (diff ₹0.00); 5,677 original-order refunds vs 5,710 by processing date."),
        ("Statistical significance &amp; CI checks (M4):", "Customer kept as unit of analysis (42,000 users); fee fidelity 100%; bootstrap mean-diff p=1.20e−10 cross-checked with Welch p=1.66e−10; Mann–Whitney U (p=0.016) separated as rank estimand; W16 95% CI [−7.50%, +7.44%] &amp; Day-order p=0.2752 verified."),
        ("Microsoft TMDL serializer validation (M5):", "Parsed SemanticModel directly with Power BI Desktop's <i>Microsoft.PowerBI.Tabular.TmdlSerializer</i> DLL: <b>12 tables, 10 relationships, 80 measures, 0 bad/swallowed expressions</b>."),
        ("Microsoft live JSON schema validation (M5):", "Validated all <b>77</b> PBIP, PBISM, PBIR, page.json, and visual.json files against Microsoft's public $schema URLs (<b>0 schema errors</b>)."),
        ("Manual Power BI Desktop &amp; visual inspection (M5–M6):", "Opened PBIP live in Power BI Desktop 2.161.851.0 across Pages 1–4, inspected rendered PNG/PDF outputs at high resolution, and confirmed <i>cfo_decision_memo.pdf</i> is strictly 1 page with crisp ₹/− glyphs."),
    ]
    t2_data = [[Paragraph(f"<b>{i}. {k}</b>", s_td), Paragraph(v, s_td)] for i, (k, v) in enumerate(checks, 1)]
    t2 = Table(t2_data, colWidths=[cw * 0.34, cw * 0.66])
    t2.setStyle(TableStyle([
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [WHITE, BG_LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t2)
    story.append(PageBreak())
    story.append(Spacer(1, -9 * mm))  # sit neatly below Page 2 slim header bar

    # 3. One Actual AI Mistake & Correction
    story.append(sec_banner("3. ONE ACTUAL AI MISTAKE &amp; CORRECTION (DOCUMENTED EVIDENCE)", cw, bg=RED))
    story.append(Spacer(1, 2.5 * mm))

    err_box = Table([[Paragraph(
        "<b>Mistake Identified:</b> On Page 4 (<i>City &amp; Customer Insights</i>), the AI-generated visual "
        "<b>“Day vs Night Orders by City”</b> (<i>p4_cht_dn_city/visual.json</i>) initially used the invalid identifier "
        "<b><font face='DV-Bold'>stackedColumnChart</font></b> instead of Power BI Desktop's native Stacked Column Chart ID "
        "<b><font face='DV-Bold'>columnChart</font></b>.<br/>"
        "<b>Error Shown in Power BI Desktop:</b> <i>“To see this custom visual, add it to this report first: stackedColumnChart”</i>",
        s_box
    )]], colWidths=[cw])
    err_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), RED_BG),
        ("BOX", (0, 0), (-1, -1), 0.9, RED),
        ("LINEBEFORE", (0, 0), (0, -1), 3.0, RED),
        ("TOPPADDING", (0, 0), (-1, -1), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(err_box)
    story.append(Spacer(1, 3.0 * mm))

    m_rows = [
        [Paragraph("Stage", s_th), Paragraph("Observed Detail", s_th)],
        [Paragraph("What Went Wrong", s_td_b), Paragraph("In Power BI's internal registry, Clustered Column is <i>clusteredColumnChart</i> while Stacked Column is <b>columnChart</b> (not <i>stackedColumnChart</i>). An unrecognized string is treated as a third-party AppSource custom visual.", s_td)],
        [Paragraph("Why Schema Check Missed It", s_td_b), Paragraph("Microsoft's public PBIR <i>visualContainer/2.1.0</i> JSON schema accepts any string in <i>visualType</i> (to allow custom visuals). Thus all 77 files returned 0 schema errors, and <i>TmdlSerializer</i> checks only the data model — not visual IDs.", s_td)],
        [Paragraph("How It Was Detected", s_td_b), Paragraph("Manual testing inside Microsoft Power BI Desktop 2.161.851.0 immediately surfaced the AppSource custom-visual prompt on Page 4.", s_td)],
        [Paragraph("How It Was Corrected", s_td_b), Paragraph("Audited every visualType across Pages 1–4 (confirming only <i>p4_cht_dn_city</i> was invalid), checked Microsoft Learn docs, and replaced <i>stackedColumnChart</i> → <b>columnChart</b> in both <i>p4_cht_dn_city/visual.json</i> and <i>src/add_pbip_page4.py</i>. All fields, measures, title, layout, and Pages 1–3 stayed untouched.", s_td)],
        [Paragraph("How It Was Validated", s_td_b), Paragraph("Confirmed <b>0</b> remaining <i>stackedColumnChart</i> hits; <i>TmdlSerializer</i> PASS (12 tables, 10 rels, 80 measures, 0 bad); live JSON schema PASS (77 files, 0 errors); live <i>PBIDesktop.exe</i> launch PASS (<i>Zippto_Night_Owl</i>, 262.8 MB, no error dialog); manual user check confirmed clean rendering.", s_td)],
    ]
    tm = Table(m_rows, colWidths=[cw * 0.25, cw * 0.75])
    tm.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, BG_LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.6),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(tm)
    story.append(Spacer(1, 5.5 * mm))

    # 4. Human Oversight
    story.append(sec_banner("4. WHY HUMAN OVERSIGHT WAS ESSENTIAL", cw, bg=ROYAL))
    story.append(Spacer(1, 2.2 * mm))
    oversight_items = [
        "<b>Statistical rigor &amp; estimand discipline:</b> Human review prevented overstating findings — separating the primary ITT mean-difference estimand (bootstrap/Welch) from the rank-based Mann–Whitney U test, replacing absolute claims (<i>“no spillover”</i>, <i>“proof of zero effect”</i>) with 95% confidence intervals, and distinguishing causal Variable CM from descriptive fixed store-cost allocation.",
        "<b>Security &amp; system approvals:</b> Human confirmation governed Administrator-level installs (MySQL Community Server 8.4.9, Power BI Desktop 2.161.851.0) and ensured database credentials stayed strictly inside a local gitignored <i>.env</i> file rather than chat, scripts, or logs.",
        "<b>Runtime visual testing:</b> Only manual testing inside Power BI Desktop exposed the invalid <i>stackedColumnChart</i> identifier — proving automated syntax/schema checks cannot substitute for testing inside the target application.",
        "<b>Executive judgment &amp; assumptions:</b> Approving the CFO memo required validating underlying assumptions (22% goods margin, refund inventory-recovery sensitivity, excluded cancellations, and minor pre-launch imbalances) so strategic recommendations stayed proportional to evidence.",
    ]
    for it in oversight_items:
        story.append(Paragraph(f"• {it}", s_body))
    story.append(Spacer(1, 4.5 * mm))

    # 5. Final Conclusion
    story.append(sec_banner("5. FINAL CONCLUSION", cw, bg=GREEN))
    story.append(Spacer(1, 2.2 * mm))
    conc_box = Table([[Paragraph(
        "<b>Assessment:</b> AI delivered major speed and reproducibility gains across the Zippto Night Owl pipeline — accelerating data cleaning, unit-economics modeling, MySQL 8.4 query execution, SciPy bootstrapping, TMDL/PBIR generation, and executive memo creation. "
        "Its key limitation is generating plausible-looking details that still require empirical validation (as demonstrated by <i>stackedColumnChart</i> vs native <i>columnChart</i> and the need to refine statistical wording). "
        "Combining AI acceleration with <b>automated assertions, cross-tool reconciliation (Python ↔ MySQL ↔ Power BI), official Microsoft validators, and disciplined human review</b> produced a trustworthy, audit-ready analytics deliverable.",
        s_ok
    )]], colWidths=[cw])
    conc_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GREEN_BG),
        ("BOX", (0, 0), (-1, -1), 0.9, GREEN),
        ("LINEBEFORE", (0, 0), (0, -1), 3.0, GREEN),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(conc_box)

    doc.build(story, onFirstPage=draw_header_footer, onLaterPages=draw_header_footer)
    raw = OUT_PDF.read_bytes()
    n_pages = raw.count(b"/Type /Page") - raw.count(b"/Type /Pages")
    print(f"PDF generated cleanly: {OUT_PDF} ({len(raw):,} bytes, {n_pages} page(s))")


if __name__ == "__main__":
    build_pdf()
