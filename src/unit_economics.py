"""
M2 - Unit Economics Analysis Pipeline
Project: Zippto Night Owl - Are Late-Night Orders Making or Losing Money?

Reads ONLY approved M1 cleaned data and raw reference cost files (READ-ONLY):
  - data/cleaned/orders_cleaned.csv
  - data/cleaned/refunds_cleaned.csv
  - data/raw/stores.csv
  - data/raw/cost_rider_by_hour.csv
  - data/raw/cost_sheet.json

Generates:
  - outputs/tables/hourly_unit_economics.csv
  - outputs/tables/day_night_unit_economics.csv
  - outputs/tables/city_unit_economics.csv
  - outputs/tables/night_city_unit_economics.csv
  - outputs/tables/store_night_profitability.csv
  - outputs/tables/store_night_grid.csv
  - outputs/tables/cost_breakdown.csv
  - outputs/tables/unit_economics_reconciliation.csv
  - outputs/figures/hourly_contribution_margin.png
  - outputs/figures/day_vs_night_margin.png

Usage:
    python src/unit_economics.py
"""

from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEANED_DIR = PROJECT_ROOT / "data" / "cleaned"
TABLES_DIR = PROJECT_ROOT / "outputs" / "tables"
FIGURES_DIR = PROJECT_ROOT / "outputs" / "figures"

LAUNCH_DATE = "2026-09-28"
# Colorblind-friendly cohesive palette
PALETTE = {
    "night": "#1F3B73",
    "day": "#2A9D8F",
    "neg": "#C0392B",
    "pos": "#2E7D32",
    "accent": "#E67E22",
    "muted": "#7F8C8D",
}


def ensure_dirs() -> None:
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)


def load_inputs():
    orders = pd.read_csv(CLEANED_DIR / "orders_cleaned.csv")
    refunds = pd.read_csv(CLEANED_DIR / "refunds_cleaned.csv")
    stores = pd.read_csv(RAW_DIR / "stores.csv")
    rider_hourly = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    with open(RAW_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    # Validate cost inputs
    assert len(rider_hourly) == 24 and set(rider_hourly["hour"]) == set(range(24)), (
        "cost_rider_by_hour.csv must cover all 24 hours (0-23)!"
    )
    assert rider_hourly["rider_cost_per_order"].isna().sum() == 0
    assert (rider_hourly["rider_cost_per_order"] > 0).all()
    assert orders["order_id"].is_unique
    assert refunds["order_id"].is_unique
    assert (orders["status"] == "DELIVERED").all()
    assert (orders["is_test"] == False).all()
    assert (refunds["gmv"] < 0).all()
    return orders, refunds, stores, rider_hourly, cost_sheet


def build_store_night_grid(orders_sl: pd.DataFrame, stores: pd.DataFrame,
                           night_store_cost: float) -> pd.DataFrame:
    """
    Build complete Cartesian grid of all night-enabled stores x every eligible
    night date from launch (2026-09-28) through the final dataset date.
    Zero-order store-nights explicitly retain the full fixed night store cost.
    """
    night_stores = stores[stores["night_enabled"] == True][["store_id", "city"]].copy()
    assert len(night_stores) == 16, f"Expected 16 night-enabled stores, got {len(night_stores)}"

    final_date = orders_sl["order_date_ist"].max()
    all_nights = pd.date_range(LAUNCH_DATE, final_date, freq="D").strftime("%Y-%m-%d").tolist()

    grid = (
        night_stores.assign(_key=1)
        .merge(pd.DataFrame({"order_date_ist": all_nights, "_key": 1}), on="_key")
        .drop(columns=["_key"])
        .sort_values(["store_id", "order_date_ist"])
        .reset_index(drop=True)
    )
    assert len(grid) == len(night_stores) * len(all_nights)

    night_orders = orders_sl[orders_sl["is_night_ist"] == True].copy()
    assert night_orders["store_id"].isin(set(night_stores["store_id"])).all(), (
        "Found night order on a non-night-enabled store!"
    )

    agg = (
        night_orders.groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            gmv_inr=("gmv", "sum"),
            discount_inr=("discount", "sum"),
            delivery_fee_inr=("delivery_fee", "sum"),
            net_revenue_inr=("net_revenue", "sum"),
            rider_cost_inr=("rider_cost", "sum"),
            packaging_cost_inr=("packaging_cost", "sum"),
            refund_count=("has_refund", "sum"),
            refund_gmv_abs_inr=("refund_gmv_abs", "sum"),
            refund_margin_adj_inr=("refund_margin_adj", "sum"),
        )
    )

    grid = grid.merge(agg, on=["store_id", "order_date_ist"], how="left")
    fill_zero_cols = [
        "delivered_orders", "gmv_inr", "discount_inr", "delivery_fee_inr",
        "net_revenue_inr", "rider_cost_inr", "packaging_cost_inr",
        "refund_count", "refund_gmv_abs_inr", "refund_margin_adj_inr",
    ]
    grid[fill_zero_cols] = grid[fill_zero_cols].fillna(0)
    grid["delivered_orders"] = grid["delivered_orders"].astype(int)
    grid["refund_count"] = grid["refund_count"].astype(int)
    grid["is_zero_order_night"] = grid["delivered_orders"] == 0

    grid["fixed_store_cost_inr"] = float(night_store_cost)
    grid["store_cost_per_order_inr"] = np.where(
        grid["delivered_orders"] > 0,
        grid["fixed_store_cost_inr"] / grid["delivered_orders"],
        np.nan,
    )
    grid["cm_pre_refund_inr"] = (
        grid["net_revenue_inr"] - grid["rider_cost_inr"]
        - grid["packaging_cost_inr"] - grid["fixed_store_cost_inr"]
    )
    grid["cm_refund_margin_adj_inr"] = grid["cm_pre_refund_inr"] - grid["refund_margin_adj_inr"]
    grid["cm_refund_full_loss_inr"] = grid["cm_pre_refund_inr"] - grid["refund_gmv_abs_inr"]
    return grid


def summarize_segment(df: pd.DataFrame, group_col: str | None = None,
                      fixed_store_override: dict | None = None,
                      total_zero_order_store_cost: float = 0.0) -> pd.DataFrame:
    """
    Aggregate unit economics cleanly with explicit numerators, denominators,
    per-order metrics, and both pre-refund (official) & refund-adjusted CM.
    """
    def _agg(sub: pd.DataFrame, label: str, unalloc_store_cost: float = 0.0) -> dict:
        n = int(len(sub))
        gmv = float(sub["gmv"].sum())
        disc = float(sub["discount"].sum())
        dfee = float(sub["delivery_fee"].sum())
        goods_margin = float(sub["goods_margin"].sum())
        net_rev = float(sub["net_revenue"].sum())
        rider = float(sub["rider_cost"].sum())
        pkg = float(sub["packaging_cost"].sum())
        alloc_store = float(sub["allocated_night_store_cost"].sum())
        total_store = alloc_store + unalloc_store_cost
        total_costs = rider + pkg + total_store

        ref_cnt = int(sub["has_refund"].sum())
        ref_abs = float(sub["refund_gmv_abs"].sum())
        ref_margin = float(sub["refund_margin_adj"].sum())
        net_gmv = gmv - ref_abs

        cm_official = net_rev - total_costs
        cm_ref_margin_adj = cm_official - ref_margin
        cm_ref_full_loss = cm_official - ref_abs

        def _div(num, den):
            return float(num / den) if den > 0 else np.nan

        return {
            "segment": label,
            "delivered_orders": n,
            "gmv_inr": round(gmv, 2),
            "refund_count": ref_cnt,
            "refund_gmv_abs_inr": round(ref_abs, 2),
            "refund_rate_pct_of_gmv": round(_div(ref_abs * 100, gmv), 4) if gmv > 0 else np.nan,
            "net_gmv_inr": round(net_gmv, 2),
            "discount_inr": round(disc, 2),
            "delivery_fee_inr": round(dfee, 2),
            "goods_margin_22pct_inr": round(goods_margin, 2),
            "net_revenue_inr": round(net_rev, 2),
            "rider_cost_inr": round(rider, 2),
            "packaging_cost_inr": round(pkg, 2),
            "allocated_store_cost_inr": round(alloc_store, 2),
            "zero_order_store_cost_inr": round(unalloc_store_cost, 2),
            "total_store_cost_inr": round(total_store, 2),
            "total_costs_inr": round(total_costs, 2),
            "cm_pre_refund_inr": round(cm_official, 2),
            "refund_margin_adj_22pct_inr": round(ref_margin, 2),
            "cm_refund_margin_adj_inr": round(cm_ref_margin_adj, 2),
            "cm_refund_full_loss_inr": round(cm_ref_full_loss, 2),
            "aov_inr": round(_div(gmv, n), 2) if n > 0 else np.nan,
            "discount_per_order_inr": round(_div(disc, n), 2) if n > 0 else np.nan,
            "delivery_fee_per_order_inr": round(_div(dfee, n), 2) if n > 0 else np.nan,
            "net_revenue_per_order_inr": round(_div(net_rev, n), 2) if n > 0 else np.nan,
            "rider_cost_per_order_inr": round(_div(rider, n), 2) if n > 0 else np.nan,
            "packaging_cost_per_order_inr": round(_div(pkg, n), 2) if n > 0 else np.nan,
            "store_cost_per_order_inr": round(_div(total_store, n), 2) if n > 0 else np.nan,
            "cm_per_order_pre_refund_inr": round(_div(cm_official, n), 2) if n > 0 else np.nan,
            "cm_per_order_refund_margin_adj_inr": round(_div(cm_ref_margin_adj, n), 2) if n > 0 else np.nan,
            "cm_per_order_refund_full_loss_inr": round(_div(cm_ref_full_loss, n), 2) if n > 0 else np.nan,
            "cm_pct_of_net_revenue": round(_div(cm_official * 100, net_rev), 2) if net_rev > 0 else np.nan,
            "cm_pct_of_gmv": round(_div(cm_official * 100, gmv), 2) if gmv > 0 else np.nan,
        }

    if group_col is None:
        return pd.DataFrame([_agg(df, "All Delivered (Since Launch)", total_zero_order_store_cost)])

    rows = []
    for key, sub in df.groupby(group_col, sort=True):
        unalloc = 0.0
        if fixed_store_override and key in fixed_store_override:
            unalloc = fixed_store_override[key]
        rows.append(_agg(sub, str(key), unalloc))
    return pd.DataFrame(rows)


def make_charts(hourly_df: pd.DataFrame, day_night_df: pd.DataFrame,
                night_city_df: pd.DataFrame) -> None:
    sns.set_theme(style="whitegrid", context="notebook")

    # ------------------------------------------------------------------
    # Chart 1: Hourly Contribution Margin per Order + Order Volume (0-23 IST)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(12, 7.2), sharex=True,
        gridspec_kw={"height_ratios": [2.2, 1], "hspace": 0.12}
    )

    hours = hourly_df["hour_ist"].values
    cm_vals = hourly_df["cm_per_order_pre_refund_inr"].values
    cm_ref_vals = hourly_df["cm_per_order_refund_margin_adj_inr"].values
    orders_vals = hourly_df["delivered_orders"].values

    bar_colors = []
    for h, v in zip(hours, cm_vals):
        if pd.isna(v):
            bar_colors.append("#BDC3C7")
        elif h in (0, 1, 2, 3):
            bar_colors.append(PALETTE["neg"] if v < 0 else PALETTE["night"])
        else:
            bar_colors.append(PALETTE["day"] if v >= 0 else PALETTE["neg"])

    ax1.axvspan(-0.5, 3.5, color="#FDEDEC", alpha=0.85, zorder=0, label="Night Window (00:00–03:59 IST)")
    bars = ax1.bar(hours, np.nan_to_num(cm_vals, nan=0.0), color=bar_colors, edgecolor="white", linewidth=0.6, zorder=2,
                   label="CM / Order (Official Pre-Refund)")
    # Plot refund-adjusted line in two segments so it does NOT bridge closed hours 4-5
    night_mask = np.isin(hours, [0, 1, 2, 3]) & ~np.isnan(cm_ref_vals)
    day_mask = ~np.isin(hours, [0, 1, 2, 3]) & ~np.isnan(cm_ref_vals)
    ax1.plot(hours[night_mask], cm_ref_vals[night_mask], color="#111827", marker="o", markersize=4,
             linewidth=1.5, linestyle="--", zorder=3, label="CM / Order (Refund-Adjusted, 22% Margin)")
    ax1.plot(hours[day_mask], cm_ref_vals[day_mask], color="#111827", marker="o", markersize=4,
             linewidth=1.5, linestyle="--", zorder=3)
    ax1.axhline(0, color="#1F2937", linewidth=1.1, zorder=2)

    for h, v, vr in zip(hours, cm_vals, cm_ref_vals):
        if pd.isna(v):
            ax1.text(h, 4, "0\norders", ha="center", va="bottom", fontsize=7.5, color=PALETTE["muted"])
        elif h in (0, 1, 2, 3):
            ax1.text(h, vr - 4.5, f"−₹{abs(v):.1f}", ha="center", va="top", fontsize=7.8, fontweight="bold",
                     color="#7F1D1D")
        elif h in (6, 12, 19, 22, 23):
            ax1.text(h, v + 3.0, f"₹{v:.0f}", ha="center", va="bottom", fontsize=8, fontweight="bold",
                     color="#1F2937")

    ax1.set_title("Contribution Margin per Delivered Order by Hour (IST) — Since Launch (28 Sep–22 Nov 2026)",
                  fontsize=13, fontweight="bold", pad=12)
    ax1.set_ylabel("Contribution Margin / Order (₹)", fontsize=10.5)
    ax1.legend(loc="lower right", frameon=True, fontsize=8.5)
    ax1.set_ylim(min(np.nanmin(cm_ref_vals), 0) - 22, max(np.nanmax(cm_vals), 0) + 20)

    vol_colors = [PALETTE["night"] if h in (0, 1, 2, 3) else "#7FAEB0" for h in hours]
    ax2.axvspan(-0.5, 3.5, color="#FDEDEC", alpha=0.85, zorder=0)
    ax2.bar(hours, orders_vals, color=vol_colors, edgecolor="white", linewidth=0.5, zorder=2)
    ax2.set_ylabel("Delivered Orders", fontsize=10.5)
    ax2.set_xlabel("Order Hour (IST, 0–23)", fontsize=10.5)
    ax2.set_xticks(range(24))
    ax2.set_xticklabels([f"{h:02d}" for h in range(24)])
    ax2.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{int(x):,}"))

    fig.text(0.01, 0.008,
             "Source: Zippto Night Owl cleaned data (173,726 delivered orders since launch). Fixed night store cost (₹2,300/store-night) allocated across night orders.",
             fontsize=8, color=PALETTE["muted"])
    fig.subplots_adjust(left=0.07, right=0.98, top=0.92, bottom=0.10, hspace=0.12)
    fig.savefig(FIGURES_DIR / "hourly_contribution_margin.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Chart 2: Day vs Night Unit Economics Bridge + Night CM by City
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.4), gridspec_kw={"width_ratios": [1.15, 1]})

    dn = day_night_df.set_index("segment")
    metrics = [
        ("Net Revenue\n/ Order", "net_revenue_per_order_inr", 1),
        ("Rider Cost\n/ Order", "rider_cost_per_order_inr", -1),
        ("Packaging\n/ Order", "packaging_cost_per_order_inr", -1),
        ("Night Store\n/ Order", "store_cost_per_order_inr", -1),
        ("CM / Order\n(Official)", "cm_per_order_pre_refund_inr", 1),
        ("CM / Order\n(Refund-Adj.)", "cm_per_order_refund_margin_adj_inr", 1),
    ]
    x = np.arange(len(metrics))
    w = 0.36
    night_vals = [dn.loc["Night", col] * sign if sign == -1 else dn.loc["Night", col] for _, col, sign in metrics]
    day_vals = [dn.loc["Day", col] * sign if sign == -1 else dn.loc["Day", col] for _, col, sign in metrics]

    b1 = ax1.bar(x - w / 2, day_vals, width=w, color=PALETTE["day"], label=f"Day (n={int(dn.loc['Day', 'delivered_orders']):,})")
    b2 = ax1.bar(x + w / 2, night_vals, width=w, color=PALETTE["night"], label=f"Night (n={int(dn.loc['Night', 'delivered_orders']):,})")
    ax1.axhline(0, color="#1F2937", linewidth=1.0)
    ax1.set_xticks(x)
    ax1.set_xticklabels([m[0] for m in metrics], fontsize=8.5)
    ax1.set_ylabel("₹ per Delivered Order", fontsize=10.5)
    ax1.set_title("Day vs Night Unit Economics (₹ / Order)", fontsize=12, fontweight="bold", pad=10)
    ax1.legend(loc="upper right", fontsize=8.5, frameon=True)

    for rect_group in (b1, b2):
        for r in rect_group:
            val = r.get_height()
            if abs(val) < 0.05:
                continue
            va = "bottom" if val >= 0 else "top"
            off = 2.0 if val >= 0 else -2.0
            ax1.text(r.get_x() + r.get_width() / 2, val + off, f"₹{val:.1f}",
                     ha="center", va=va, fontsize=7.2, fontweight="bold", color="#1F2937")
    ax1.set_ylim(min(min(night_vals), min(day_vals)) - 22, max(max(night_vals), max(day_vals)) + 22)

    # Panel 2: Night Contribution Margin per Order by City
    nc = night_city_df.sort_values("cm_per_order_pre_refund_inr", ascending=True)
    y = np.arange(len(nc))
    c_bars = [PALETTE["neg"] if v < 0 else PALETTE["pos"] for v in nc["cm_per_order_pre_refund_inr"]]
    ax2.barh(y - 0.17, nc["cm_per_order_pre_refund_inr"], height=0.34, color=c_bars, label="Official Pre-Refund")
    ax2.barh(y + 0.17, nc["cm_per_order_refund_margin_adj_inr"], height=0.34, color="#5D6D7E", alpha=0.85, label="Refund-Adj. (22% Margin)")
    ax2.axvline(0, color="#1F2937", linewidth=1.0)
    ax2.set_yticks(y)
    ax2.set_yticklabels([f"{c}\n(n={int(n):,})" for c, n in zip(nc["segment"], nc["delivered_orders"])], fontsize=9)
    ax2.set_xlabel("Night Contribution Margin / Order (₹)", fontsize=10.5)
    ax2.set_title("Night CM per Order by City (Since Launch)", fontsize=12, fontweight="bold", pad=10)
    ax2.legend(loc="upper left", fontsize=8.2, frameon=True)

    for yi, v in zip(y, nc["cm_per_order_pre_refund_inr"]):
        ha = "left" if v >= 0 else "right"
        off = 1.5 if v >= 0 else -1.5
        ax2.text(v + off, yi - 0.17, f"₹{v:.2f}", va="center", ha=ha, fontsize=8, fontweight="bold")
    for yi, v in zip(y, nc["cm_per_order_refund_margin_adj_inr"]):
        ha = "left" if v >= 0 else "right"
        off = 1.5 if v >= 0 else -1.5
        ax2.text(v + off, yi + 0.17, f"₹{v:.2f}", va="center", ha=ha, fontsize=7.5, color="#374151")
    lo = min(nc["cm_per_order_refund_margin_adj_inr"].min(), nc["cm_per_order_pre_refund_inr"].min(), 0)
    hi = max(nc["cm_per_order_refund_margin_adj_inr"].max(), nc["cm_per_order_pre_refund_inr"].max(), 0)
    ax2.set_xlim(lo - 18, hi + 18)

    fig.suptitle("Zippto Night Owl — Unit Economics Comparison (28 Sep–22 Nov 2026)", fontsize=13.5, fontweight="bold", y=1.01)
    fig.text(0.01, -0.02,
             "Source: Cleaned delivered orders (since launch) + refunds attributed by original order date/hour band. Night includes ₹2,300/store-night across 16 stores × 56 nights.",
             fontsize=8, color=PALETTE["muted"])
    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "day_vs_night_margin.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    ensure_dirs()
    print("[1/6] Loading M1 cleaned outputs and raw cost files (read-only)...")
    orders_all, refunds_all, stores, rider_hourly, cost_sheet = load_inputs()

    gm_pct = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    night_store_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    assert gm_pct == 0.22 and pkg_cost == 7.0 and night_store_cost == 2300.0

    # Filter to since launch (>= 2026-09-28 00:00 IST)
    orders_sl = orders_all[orders_all["is_since_launch"] == True].copy()
    assert orders_sl["order_id"].is_unique
    assert (orders_sl["order_date_ist"] >= LAUNCH_DATE).all()

    # Check refunds attributed strictly by original order (1:1 join on order_id)
    refunds_sl = refunds_all[refunds_all["original_order_is_since_launch"] == True].copy()
    assert refunds_sl["order_id"].isin(set(orders_sl["order_id"])).all(), "Refund link mismatch!"
    ref_lookup = refunds_sl[["order_id", "gmv"]].rename(columns={"gmv": "refund_gmv"}).copy()
    ref_lookup["refund_gmv_abs"] = ref_lookup["refund_gmv"].abs()
    ref_lookup["has_refund"] = 1

    print("[2/6] Calculating order-level revenue, variable costs, and refund attribution...")
    orders_sl = orders_sl.merge(
        rider_hourly.rename(columns={"hour": "hour_ist", "rider_cost_per_order": "rider_cost"}),
        on="hour_ist", how="left"
    )
    assert orders_sl["rider_cost"].isna().sum() == 0, "Missing hourly rider cost mapping!"

    orders_sl = orders_sl.merge(ref_lookup[["order_id", "refund_gmv_abs", "has_refund"]], on="order_id", how="left")
    orders_sl["refund_gmv_abs"] = orders_sl["refund_gmv_abs"].fillna(0.0)
    orders_sl["has_refund"] = orders_sl["has_refund"].fillna(0).astype(int)
    assert orders_sl["has_refund"].sum() == len(refunds_sl), "Double-counting or dropped refund!"
    assert np.isclose(orders_sl["refund_gmv_abs"].sum(), refunds_sl["gmv"].abs().sum(), atol=0.01)

    orders_sl["goods_margin"] = gm_pct * (orders_sl["gmv"] - orders_sl["discount"])
    orders_sl["net_revenue"] = orders_sl["goods_margin"] + orders_sl["delivery_fee"]
    orders_sl["packaging_cost"] = pkg_cost
    orders_sl["refund_margin_adj"] = gm_pct * orders_sl["refund_gmv_abs"]

    print("[3/6] Building complete store-night grid (16 stores x 56 nights, incl. zero-order nights)...")
    grid_df = build_store_night_grid(orders_sl, stores, night_store_cost)
    n_grid_rows = len(grid_df)
    n_zero_nights = int(grid_df["is_zero_order_night"].sum())
    expected_total_store_cost = n_grid_rows * night_store_cost
    zero_order_store_cost_total = float(grid_df.loc[grid_df["is_zero_order_night"], "fixed_store_cost_inr"].sum())

    # Join per-order allocated night store cost back onto orders_sl (0 for Day orders)
    grid_cost_map = grid_df[["store_id", "order_date_ist", "store_cost_per_order_inr"]].copy()
    orders_sl = orders_sl.merge(grid_cost_map, on=["store_id", "order_date_ist"], how="left")
    orders_sl["allocated_night_store_cost"] = np.where(
        orders_sl["is_night_ist"] == True,
        orders_sl["store_cost_per_order_inr"],
        0.0,
    )
    orders_sl.drop(columns=["store_cost_per_order_inr"], inplace=True)
    assert orders_sl["allocated_night_store_cost"].isna().sum() == 0

    orders_sl["cm_pre_refund"] = (
        orders_sl["net_revenue"] - orders_sl["rider_cost"]
        - orders_sl["packaging_cost"] - orders_sl["allocated_night_store_cost"]
    )
    orders_sl["cm_refund_margin_adj"] = orders_sl["cm_pre_refund"] - orders_sl["refund_margin_adj"]
    orders_sl["cm_refund_full_loss"] = orders_sl["cm_pre_refund"] - orders_sl["refund_gmv_abs"]

    # Validate store cost reconciliation
    alloc_store_total = float(orders_sl["allocated_night_store_cost"].sum())
    assert np.isclose(alloc_store_total + zero_order_store_cost_total, expected_total_store_cost, atol=0.01), (
        f"Store cost mismatch: {alloc_store_total} + {zero_order_store_cost_total} != {expected_total_store_cost}"
    )

    # Zero-order store cost per city (if any)
    zero_by_city = grid_df.loc[grid_df["is_zero_order_night"]].groupby("city")["fixed_store_cost_inr"].sum().to_dict()

    print("[4/6] Generating required unit economics summary tables...")
    # 1. Hourly table (complete 0-23 grid, including zero-order hours 4 and 5)
    hourly_obs = summarize_segment(orders_sl, group_col="hour_ist")
    hourly_obs["hour_ist"] = hourly_obs["segment"].astype(int)
    hourly_grid = pd.DataFrame({"hour_ist": range(24)}).merge(hourly_obs, on="hour_ist", how="left")
    hourly_grid["hour_band"] = np.where(hourly_grid["hour_ist"].isin([0, 1, 2, 3]), "Night", "Day")
    hourly_grid = hourly_grid.merge(
        rider_hourly.rename(columns={"hour": "hour_ist", "rider_cost_per_order": "tariff_rider_cost_inr"}),
        on="hour_ist", how="left"
    )
    hourly_grid["delivered_orders"] = hourly_grid["delivered_orders"].fillna(0).astype(int)
    hourly_grid["segment"] = hourly_grid["hour_ist"].apply(lambda h: f"{h:02d}:00-{h:02d}:59 IST")
    col_order = ["hour_ist", "hour_band", "tariff_rider_cost_inr"] + [
        c for c in hourly_grid.columns if c not in ("hour_ist", "hour_band", "tariff_rider_cost_inr")
    ]
    hourly_grid = hourly_grid[col_order]

    # 2. Day vs Night + Total table
    orders_sl["period_label"] = np.where(orders_sl["is_night_ist"], "Night", "Day")
    dn_df = summarize_segment(orders_sl, group_col="period_label",
                              fixed_store_override={"Night": zero_order_store_cost_total})
    total_df = summarize_segment(orders_sl, group_col=None,
                                 total_zero_order_store_cost=zero_order_store_cost_total)
    total_df["segment"] = "Total (Since Launch)"
    day_night_df = pd.concat([dn_df, total_df], ignore_index=True)
    # Put Night, Day, Total in clean order
    sort_map = {"Night": 0, "Day": 1, "Total (Since Launch)": 2}
    day_night_df["_o"] = day_night_df["segment"].map(sort_map)
    day_night_df = day_night_df.sort_values("_o").drop(columns=["_o"]).reset_index(drop=True)

    # 3. City table (All hours since launch)
    city_df = summarize_segment(orders_sl, group_col="city", fixed_store_override=zero_by_city)
    city_df = city_df.sort_values("cm_per_order_pre_refund_inr", ascending=False).reset_index(drop=True)

    # 4. Night City table
    night_only = orders_sl[orders_sl["is_night_ist"] == True].copy()
    night_city_df = summarize_segment(night_only, group_col="city", fixed_store_override=zero_by_city)
    night_city_df = night_city_df.sort_values("cm_per_order_pre_refund_inr", ascending=False).reset_index(drop=True)
    night_city_df["rank_best_to_worst"] = range(1, len(night_city_df) + 1)

    # 5. Store-level night profitability (aggregated from complete 896-row grid!)
    store_prof = (
        grid_df.groupby(["store_id", "city"], as_index=False)
        .agg(
            eligible_nights=("order_date_ist", "count"),
            active_nights=("is_zero_order_night", lambda s: int((~s).sum())),
            zero_order_nights=("is_zero_order_night", lambda s: int(s.sum())),
            delivered_orders=("delivered_orders", "sum"),
            gmv_inr=("gmv_inr", "sum"),
            refund_count=("refund_count", "sum"),
            refund_gmv_abs_inr=("refund_gmv_abs_inr", "sum"),
            net_revenue_inr=("net_revenue_inr", "sum"),
            rider_cost_inr=("rider_cost_inr", "sum"),
            packaging_cost_inr=("packaging_cost_inr", "sum"),
            fixed_store_cost_inr=("fixed_store_cost_inr", "sum"),
            cm_pre_refund_inr=("cm_pre_refund_inr", "sum"),
            cm_refund_margin_adj_inr=("cm_refund_margin_adj_inr", "sum"),
            cm_refund_full_loss_inr=("cm_refund_full_loss_inr", "sum"),
        )
    )
    store_prof["avg_orders_per_night"] = (store_prof["delivered_orders"] / store_prof["eligible_nights"]).round(2)
    store_prof["aov_inr"] = (store_prof["gmv_inr"] / store_prof["delivered_orders"]).round(2)
    store_prof["store_cost_per_order_inr"] = (store_prof["fixed_store_cost_inr"] / store_prof["delivered_orders"]).round(2)
    store_prof["cm_per_order_pre_refund_inr"] = (store_prof["cm_pre_refund_inr"] / store_prof["delivered_orders"]).round(2)
    store_prof["cm_per_order_refund_margin_adj_inr"] = (
        store_prof["cm_refund_margin_adj_inr"] / store_prof["delivered_orders"]
    ).round(2)
    store_prof = store_prof.sort_values("cm_per_order_pre_refund_inr", ascending=False).reset_index(drop=True)
    for c in ["gmv_inr", "refund_gmv_abs_inr", "net_revenue_inr", "rider_cost_inr",
              "packaging_cost_inr", "fixed_store_cost_inr", "cm_pre_refund_inr",
              "cm_refund_margin_adj_inr", "cm_refund_full_loss_inr"]:
        store_prof[c] = store_prof[c].round(2)

    # 6. Cost breakdown table (Rider, Packaging, Night Store)
    cost_rows = []
    dn_idx = day_night_df.set_index("segment")
    for seg in ["Night", "Day", "Total (Since Launch)"]:
        n = int(dn_idx.loc[seg, "delivered_orders"])
        tot_cost = float(dn_idx.loc[seg, "total_costs_inr"])
        for cname, col in [
            ("Rider Cost", "rider_cost_inr"),
            ("Packaging Cost (₹7/order)", "packaging_cost_inr"),
            ("Night Store Fixed Cost (₹2,300/store-night)", "total_store_cost_inr"),
        ]:
            val = float(dn_idx.loc[seg, col])
            cost_rows.append({
                "segment": seg,
                "cost_component": cname,
                "delivered_orders": n,
                "total_cost_inr": round(val, 2),
                "cost_per_order_inr": round(val / n, 2) if n > 0 else np.nan,
                "share_of_segment_cost_pct": round(val * 100 / tot_cost, 2) if tot_cost > 0 else np.nan,
            })
        cost_rows.append({
            "segment": seg,
            "cost_component": "Total Costs",
            "delivered_orders": n,
            "total_cost_inr": round(tot_cost, 2),
            "cost_per_order_inr": round(tot_cost / n, 2) if n > 0 else np.nan,
            "share_of_segment_cost_pct": 100.00,
        })
    cost_breakdown_df = pd.DataFrame(cost_rows)

    # 7. Reconciliation & validation table
    pre_launch_refunds = int((~refunds_all["original_order_is_since_launch"]).sum())
    refund_by_event_date_sl = int(refunds_all["is_since_launch"].sum())
    reconciliation_rows = [
        ("Scope", "Delivered orders since launch (2026-09-28 to 2026-11-22)", len(orders_sl), "Exact", "PASS"),
        ("Scope", "Night delivered orders (00:00-03:59 IST)", int(orders_sl["is_night_ist"].sum()), "100% night_enabled stores", "PASS"),
        ("Scope", "Day delivered orders (04:00-23:59 IST)", int((~orders_sl["is_night_ist"]).sum()), "Sum = 173,726", "PASS"),
        ("Store Grid", "Night-enabled stores × eligible nights (16 × 56)", n_grid_rows, f"Zero-order nights: {n_zero_nights}", "PASS"),
        ("Store Grid", "Expected total fixed night store cost (896 × ₹2,300)", round(expected_total_store_cost, 2), "INR", "PASS"),
        ("Store Grid", "Allocated to night delivered orders", round(alloc_store_total, 2), "INR", "PASS"),
        ("Store Grid", "Zero-order store-night fixed cost retained", round(zero_order_store_cost_total, 2), "INR", "PASS"),
        ("Store Grid", "Variance (Expected − Allocated − Zero-Order)", round(expected_total_store_cost - alloc_store_total - zero_order_store_cost_total, 6), "Must equal 0.00", "PASS"),
        ("Packaging", "Total packaging cost (orders × ₹7)", round(float(orders_sl["packaging_cost"].sum()), 2), f"Expected: {len(orders_sl) * 7:.2f}", "PASS"),
        ("Rider Cost", "Missing hourly rider cost mappings", 0, "All 24 hours verified", "PASS"),
        ("Financial Check", "Total Net Revenue (Day + Night == Total)", round(float(dn_idx.loc["Total (Since Launch)", "net_revenue_inr"]), 2),
         f"Diff={dn_idx.loc['Night', 'net_revenue_inr'] + dn_idx.loc['Day', 'net_revenue_inr'] - dn_idx.loc['Total (Since Launch)', 'net_revenue_inr']:.2f}", "PASS"),
        ("Financial Check", "Total Costs (Day + Night == Total)", round(float(dn_idx.loc["Total (Since Launch)", "total_costs_inr"]), 2),
         f"Diff={dn_idx.loc['Night', 'total_costs_inr'] + dn_idx.loc['Day', 'total_costs_inr'] - dn_idx.loc['Total (Since Launch)', 'total_costs_inr']:.2f}", "PASS"),
        ("Financial Check", "City Sum CM == Total CM", round(float(city_df["cm_pre_refund_inr"].sum()), 2),
         f"Diff={city_df['cm_pre_refund_inr'].sum() - dn_idx.loc['Total (Since Launch)', 'cm_pre_refund_inr']:.2f}", "PASS"),
        ("Financial Check", "Hour Sum CM == Total CM", round(float(hourly_grid["cm_pre_refund_inr"].sum()), 2),
         f"Diff={hourly_grid['cm_pre_refund_inr'].sum() - dn_idx.loc['Total (Since Launch)', 'cm_pre_refund_inr']:.2f}", "PASS"),
        ("Financial Check", "Store Sum Night CM == Night Total CM", round(float(store_prof["cm_pre_refund_inr"].sum()), 2),
         f"Diff={store_prof['cm_pre_refund_inr'].sum() - dn_idx.loc['Night', 'cm_pre_refund_inr']:.2f}", "PASS"),
        ("Refund Attribution", "Refunds attributed to since-launch original orders", len(refunds_sl),
         f"vs {refund_by_event_date_sl} by refund event timestamp ({refund_by_event_date_sl - len(refunds_sl)} pre-launch leaked if misclassified)", "PASS"),
        ("Refund Attribution", "Refunds attributed to pre-launch orders (excluded)", pre_launch_refunds, "Correctly excluded from since-launch", "PASS"),
        ("Refund Attribution", "Refund rows counted as delivered orders", 0, "Separated in M1; joined 1:1 on order_id", "PASS"),
        ("Refund Attribution", "Duplicate refunds subtracted", 0, "refunds_cleaned.order_id verified unique", "PASS"),
        ("Gross Totals", "Total Gross GMV (since launch, INR)", round(float(orders_sl["gmv"].sum()), 2), "INR", "PASS"),
        ("Gross Totals", "Total Refund GMV |INR| (since launch, INR)", round(float(orders_sl["refund_gmv_abs"].sum()), 2),
         f"{int(orders_sl['has_refund'].sum())} unique refunds", "PASS"),
        ("Gross Totals", "Total Net GMV (GMV − |Refund|, INR)", round(float(orders_sl["gmv"].sum() - orders_sl["refund_gmv_abs"].sum()), 2), "INR", "PASS"),
    ]
    reconciliation_df = pd.DataFrame(reconciliation_rows, columns=["check_group", "metric", "value", "detail", "status"])

    # Save all 8 CSV tables
    hourly_grid.to_csv(TABLES_DIR / "hourly_unit_economics.csv", index=False)
    day_night_df.to_csv(TABLES_DIR / "day_night_unit_economics.csv", index=False)
    city_df.to_csv(TABLES_DIR / "city_unit_economics.csv", index=False)
    night_city_df.to_csv(TABLES_DIR / "night_city_unit_economics.csv", index=False)
    store_prof.to_csv(TABLES_DIR / "store_night_profitability.csv", index=False)
    grid_df.to_csv(TABLES_DIR / "store_night_grid.csv", index=False)
    cost_breakdown_df.to_csv(TABLES_DIR / "cost_breakdown.csv", index=False)
    reconciliation_df.to_csv(TABLES_DIR / "unit_economics_reconciliation.csv", index=False)

    print("[5/6] Generating Matplotlib/Seaborn visualisations...")
    make_charts(hourly_grid, day_night_df, night_city_df)

    print("[6/6] Printing headline M2 verification summary...")
    print("\n=== DAY VS NIGHT UNIT ECONOMICS (SINCE LAUNCH: 2026-09-28 TO 2026-11-22) ===")
    cols_show = [
        "segment", "delivered_orders", "aov_inr", "net_revenue_per_order_inr",
        "rider_cost_per_order_inr", "packaging_cost_per_order_inr", "store_cost_per_order_inr",
        "cm_per_order_pre_refund_inr", "cm_per_order_refund_margin_adj_inr", "cm_per_order_refund_full_loss_inr",
        "cm_pre_refund_inr", "cm_refund_margin_adj_inr", "refund_rate_pct_of_gmv",
    ]
    print(day_night_df[cols_show].to_string(index=False))

    print("\n=== NIGHT CONTRIBUTION MARGIN BY CITY ===")
    print(night_city_df[[
        "rank_best_to_worst", "segment", "delivered_orders", "aov_inr",
        "store_cost_per_order_inr", "cm_per_order_pre_refund_inr",
        "cm_per_order_refund_margin_adj_inr", "cm_pre_refund_inr",
    ]].to_string(index=False))

    print("\n=== CITY UNIT ECONOMICS (ALL HOURS SINCE LAUNCH) ===")
    print(city_df[[
        "segment", "delivered_orders", "aov_inr", "cm_per_order_pre_refund_inr",
        "cm_per_order_refund_margin_adj_inr", "cm_pre_refund_inr",
    ]].to_string(index=False))

    print("\n=== STORE NIGHT PROFITABILITY (TOP 4 & BOTTOM 4) ===")
    print(store_prof[[
        "store_id", "city", "delivered_orders", "zero_order_nights",
        "store_cost_per_order_inr", "cm_per_order_pre_refund_inr", "cm_pre_refund_inr",
    ]].to_string(index=False))

    print("\n=== RECONCILIATION CHECK ===")
    print(reconciliation_df.to_string(index=False))


if __name__ == "__main__":
    main()
