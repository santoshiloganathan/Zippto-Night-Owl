# Zippto Night Owl: Are Late-Night Orders Making or Losing Money?

A Data Analyst project analyzing ~340,000 raw grocery delivery order rows over 16 weeks (from 3 August 2026) to evaluate whether midnight-to-4:00 AM IST delivery is profitable for Zippto, and whether the free-delivery experiment drives incremental value.

> **Current Status:** **Step 1 Complete** — Project inspection, schema inventory, data dictionary, and tracking setup are done. No raw files have been modified, and no cleaning or final business calculations have been run yet. See [docs/project_progress.md](docs/project_progress.md).

---

## Technology Stack

- **Python** (Pandas, NumPy, SciPy)
- **Jupyter Notebook**
- **SQL / MySQL**
- **Matplotlib & Seaborn**
- **Power BI**
- **Git & GitHub**

---

## Project Milestones

| Milestone | Scope |
|---|---|
| **M1 — Data Quality** | Deduplicate orders, standardise city spellings, convert UTC/IST timestamps to IST, link refund rows via `order_id`, exclude test orders, record before/after row counts, and log every correction. |
| **M2 — Unit Economics** | Compute contribution margin per order incorporating GMV, discounts, delivery fee, rider cost, packaging cost, and fixed night store costs (including zero-order store-nights), analysed by hour band and city. |
| **M3 — Business Questions** | Answer all 12 official questions from `data/raw/questions.md` with SQL queries and actual verified outputs. |
| **M4 — Experiment Analysis** | Compare `free_delivery` vs `control` groups: randomisation check, conversion, order frequency, AOV, contribution margin, statistical significance, confidence intervals, and weekly novelty effects. |
| **M5 — Power BI Dashboard** | Interactive dashboard tracking orders, GMV, AOV, contribution margin/order, repeat rate, and on-time %, with city, hour band, week, and experiment group filters plus drill-down. |
| **M6 — CFO Memo** | One-page executive recommendation with final decision, three supporting evidence points, and risks/limitations. |
| **M7 — AI Judgment** | Document where AI assisted, how outputs were verified, and one real mistake made by AI along with its correction. |

---

## Repository Structure

```text
Zippto-Night-Owl/
├── data/
│   ├── raw/                     # Original read-only dataset files (DO NOT MODIFY)
│   │   ├── orders.csv
│   │   ├── customers.csv
│   │   ├── stores.csv
│   │   ├── riders.csv
│   │   ├── experiment_assignment.csv
│   │   ├── cost_rider_by_hour.csv
│   │   ├── cost_sheet.json
│   │   ├── questions.md
│   │   └── README.md
│   └── cleaned/                 # Cleaned outputs (to be generated in Step 2 / M1)
├── docs/
│   ├── dataset_inventory.md     # File sizes, row counts, schema snapshot, initial observations
│   ├── data_dictionary.md       # Column definitions, types, null counts, official rules
│   └── project_progress.md      # M1–M7 milestone tracker
├── requirements.txt             # Python dependencies
└── README.md                    # Project overview
```

---

## Setup

Install Python dependencies using a Python 3.10+ environment (e.g., Anaconda or venv):

```bash
pip install -r requirements.txt
```

---

## Data Handling Rules

1. Never modify, overwrite, or delete original files in `data/raw/`.
2. Write all cleaned datasets to `data/cleaned/`.
3. Follow the official metric definitions in `data/raw/questions.md`.
4. Verify all SQL, Python, and dashboard figures against one another before finalizing M6.
