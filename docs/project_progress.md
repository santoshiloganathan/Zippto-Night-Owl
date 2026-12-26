# Project Progress Tracker — Zippto Night Owl

Track completion status for every official milestone (M1–M7) plus initial project setup.

## Overall Status

| Phase / Milestone | Description | Status | Key Deliverables | Notes |
|---|---|---|---|---|
| **Step 1 — Setup & Inspection** | Inspect project structure, raw files, schemas, cost files, and `questions.md` | **DONE** | `docs/dataset_inventory.md`, `docs/data_dictionary.md`, `docs/project_progress.md`, `requirements.txt`, `README.md` | Raw files untouched; no cleaning or business answers computed yet |
| **M1 — Data Quality** | Duplicates, city spellings, UTC→IST conversion, refund linking, test order exclusion, before/after row counts & cleaning log | **DONE** | `src/data_cleaning.py`, `notebooks/02_data_quality_cleaning.ipynb`, `data/cleaned/orders_cleaned.csv`, `data/cleaned/refunds_cleaned.csv`, `data/cleaned/city_mapping.csv`, `outputs/tables/data_quality_summary.csv`, `reports/data_quality_report.md` | 340,249 raw → 316,981 delivered + 10,005 refunds; 3,702 duplicates removed; 102,224 raw UTC rows; 900 unique test orders excluded; 0 unresolved issues |
| **M2 — Unit Economics** | Contribution margin per order (GMV, discounts, delivery fee, rider cost, packaging, night store fixed cost incl. zero-order store-nights) by hour band & city | **DONE** | `src/unit_economics.py`, `notebooks/03_unit_economics.ipynb`, 8 CSV tables in `outputs/tables/`, 2 PNGs in `outputs/figures/`, `reports/unit_economics_report.md` | Night CM −₹21.52/order (−₹631,513.43) vs Day +₹97.17/order (+₹14.03M); 896 store-nights (0 zero-order); ₹2,060,800 fixed cost reconciled to ₹0.00 |
| **M3 — Business Questions (Q1–Q12)** | Answer all 12 official questions from `data/raw/questions.md` with SQL/MySQL queries and actual outputs | **DONE** | `sql/schema.sql`, `sql/load_data.sql`, `sql/m3_business_questions.sql`, `src/m3_mysql_runner.py`, `notebooks/04_business_questions.ipynb`, `outputs/tables/m3_answers.csv`, `outputs/tables/m3_validation.csv`, `reports/m3_business_questions_report.md` | Executed in MySQL 8.4.9 (`zippto_night_owl`, 11 tables loaded); 12/12 validations PASS; Q12 lift +14.86% (0.7467 vs 0.6501 night orders/assigned user) |
| **M4 — Experiment Analysis** | Randomisation check (SRM/balance), conversion, frequency, AOV, contribution margin, statistical significance, CIs, weekly novelty effects | **DONE** *(validated & revised)* | `src/experiment_analysis.py`, `notebooks/05_experiment_analysis.ipynb`, 5 CSV tables in `outputs/tables/`, 3 PNGs in `outputs/figures/`, `reports/experiment_analysis_report.md` | No SRM (p=0.3389); ITT mean lift +14.85% (bootstrap p=1.20e−10; separate MW U p=0.016); no sig. day-order diff detected (p=0.2752); lift slope −4.26 pp/wk (p=0.0022; W16 −0.03%, approx 95% CI [−7.50%, +7.44%]); causal Var CM −₹12.48/user (−₹263,246.08 total); fixed store cost descriptive only |
| **M5 — Power BI Dashboard** | Orders, GMV, AOV, CM/order, repeat rate, on-time %, filters (city, hour band, week, experiment group), drill-down | **DONE** *(approved)* | `dashboard/Zippto_Night_Owl.pbip`, `dashboard/README.md`, `dashboard/DAX_Measures.md`, `dashboard/zippto_cfo_theme.json`, `src/build_pbip_page1.py`, `src/add_pbip_page2.py`, `src/add_pbip_page3.py`, `src/add_pbip_page4.py` | Pages 1–4 built, validated (80 TMDL measures, 0 bad, 77 PBIR JSONs 0 errors, native `columnChart` fix verified), and approved |
| **M6 — CFO Memo** | One-page recommendation: final decision, 3 evidence points, risks & limitations | **DONE** | `reports/cfo_decision_memo.md`, `reports/cfo_decision_memo.pdf`, `src/generate_cfo_memo_pdf.py` | Strictly 1-page A4 PDF visually verified; STOP free delivery & restore ₹25 fee; keep BLR/MUM, consolidate GUR/HYD |
| **M7 — AI Judgment** | Document where AI helped, how outputs were verified, and 1 actual AI mistake + correction | **DONE** | `reports/ai_judgment_report.md`, `reports/ai_judgment_report.pdf`, `src/generate_ai_judgment_pdf.py` | 2-page PDF visually verified; documents 8 verification layers and real Page 4 `stackedColumnChart` → `columnChart` fix |

---

## Step 1 Checklist

- [x] Inspect existing files and folders in workspace
- [x] Read files inside `data/raw/` without modifying them
- [x] Identify every dataset filename, format, size, and row/line count
- [x] Inspect column names, inferred types, nulls, and sample values
- [x] Map files to orders, customers, stores, riders, refunds, and experiment assignments
- [x] Read `cost_sheet.json` and `cost_rider_by_hour.csv`
- [x] Confirm `questions.md` is present
- [x] Create `docs/dataset_inventory.md`
- [x] Create `docs/data_dictionary.md`
- [x] Create `docs/project_progress.md`
- [x] Create `requirements.txt`
- [x] Create `README.md`

---

## Next Step (Step 2 — Pending User Approval)

- Confirm working Python/Jupyter environment.
- Load `data/raw/` datasets in Python (read-only) and perform full **M1 Data Quality Profiling & Cleaning** into `data/cleaned/`.
- Log every issue, exact affected row counts (including Q10 duplicates and Q11 UTC rows), and transformations applied.
