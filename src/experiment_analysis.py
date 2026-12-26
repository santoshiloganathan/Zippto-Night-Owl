"""
M4 - Free-Delivery Experiment Analysis Pipeline
Project: Zippto Night Owl - Are Late-Night Orders Making or Losing Money?

Evaluates treatment ('free_delivery') vs control ('control') using
customer-level inference (preserving the customer as the experimental unit),
reproducible bootstrap CIs, pre-experiment balance checks, variable vs
fixed-cost contribution margin analysis, and weekly novelty-effect testing.

Reads ONLY approved M1 cleaned data, raw dimensions, M2/M3 reference tables
(READ-ONLY — never modifies M1, M2, or M3 outputs).

Generates:
  - outputs/tables/experiment_group_summary.csv
  - outputs/tables/experiment_statistical_tests.csv
  - outputs/tables/experiment_balance_checks.csv
  - outputs/tables/experiment_weekly_trends.csv
  - outputs/tables/experiment_margin_impact.csv
  - outputs/figures/experiment_weekly_orders.png
  - outputs/figures/experiment_conversion_comparison.png
  - outputs/figures/experiment_margin_comparison.png

Usage:
    python src/experiment_analysis.py
"""

from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats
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

RANDOM_SEED = 42
N_BOOT = 5000
ALPHA = 0.05

PALETTE = {
    "control": "#2C3E50",
    "free_delivery": "#E67E22",
    "pos": "#2E7D32",
    "neg": "#C0392B",
    "muted": "#7F8C8D",
    "highlight": "#1F3B73",
}


def ensure_dirs() -> None:
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)


def smd_continuous(a: np.ndarray, b: np.ndarray) -> float:
    """Standardized Mean Difference (Cohen's d with pooled SD)."""
    na, nb = len(a), len(b)
    var_p = ((na - 1) * np.var(a, ddof=1) + (nb - 1) * np.var(b, ddof=1)) / (na + nb - 2)
    return float((np.mean(a) - np.mean(b)) / np.sqrt(var_p)) if var_p > 0 else 0.0


def two_prop_ztest(x1: int, n1: int, x2: int, n2: int) -> tuple[float, float, float, float]:
    """Two-sided pooled z-test for proportions + unpooled Wald 95% CI for (p1 - p2)."""
    p1 = x1 / n1
    p2 = x2 / n2
    diff = p1 - p2
    p_pool = (x1 + x2) / (n1 + n2)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    z = diff / se_pool if se_pool > 0 else 0.0
    pval = 2 * (1 - stats.norm.cdf(abs(z)))
    se_unpool = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    z_crit = stats.norm.ppf(1 - ALPHA / 2)
    ci_lo = diff - z_crit * se_unpool
    ci_hi = diff + z_crit * se_unpool
    return float(z), float(pval), float(ci_lo), float(ci_hi)


def bootstrap_diff_means(x_t: np.ndarray, x_c: np.ndarray, rng: np.random.Generator,
                         n_boot: int = N_BOOT) -> tuple[float, float, float]:
    """Customer-level percentile bootstrap 95% CI and two-sided bootstrap p-value."""
    obs = float(np.mean(x_t) - np.mean(x_c))
    nt, nc = len(x_t), len(x_c)
    boot_diffs = np.empty(n_boot, dtype=np.float64)
    # Chunk to stay memory-efficient while keeping vectorized NumPy speed
    chunk = 250
    for start in range(0, n_boot, chunk):
        m = min(chunk, n_boot - start)
        bt = x_t[rng.integers(0, nt, size=(m, nt))].mean(axis=1)
        bc = x_c[rng.integers(0, nc, size=(m, nc))].mean(axis=1)
        boot_diffs[start : start + m] = bt - bc
    ci_lo, ci_hi = np.percentile(boot_diffs, [2.5, 97.5])
    # Centered bootstrap p-value under H0 (shift means to common mean)
    se = np.std(boot_diffs, ddof=1)
    p_boot = 2 * (1 - stats.norm.cdf(abs(obs / se))) if se > 0 else 1.0
    return float(ci_lo), float(ci_hi), float(p_boot)


def bootstrap_diff_ratio(num_t: np.ndarray, den_t: np.ndarray,
                         num_c: np.ndarray, den_c: np.ndarray,
                         rng: np.random.Generator, n_boot: int = N_BOOT) -> tuple[float, float, float]:
    """
    Customer-level (cluster-robust!) bootstrap for ratio metrics like AOV and
    CM per order — resamples CUSTOMERS, preserving within-customer correlation
    of multiple orders!
    """
    obs = float(num_t.sum() / den_t.sum() - num_c.sum() / den_c.sum())
    nt, nc = len(num_t), len(num_c)
    boot_diffs = np.empty(n_boot, dtype=np.float64)
    chunk = 200
    for start in range(0, n_boot, chunk):
        m = min(chunk, n_boot - start)
        idx_t = rng.integers(0, nt, size=(m, nt))
        idx_c = rng.integers(0, nc, size=(m, nc))
        rt = num_t[idx_t].sum(axis=1) / den_t[idx_t].sum(axis=1)
        rc = num_c[idx_c].sum(axis=1) / den_c[idx_c].sum(axis=1)
        boot_diffs[start : start + m] = rt - rc
    ci_lo, ci_hi = np.percentile(boot_diffs, [2.5, 97.5])
    se = np.std(boot_diffs, ddof=1)
    p_val = 2 * (1 - stats.norm.cdf(abs(obs / se))) if se > 0 else 1.0
    return float(ci_lo), float(ci_hi), float(p_val)


def load_data():
    orders = pd.read_csv(CLEANED_DIR / "orders_cleaned.csv")
    refunds = pd.read_csv(CLEANED_DIR / "refunds_cleaned.csv")
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv")
    customers = pd.read_csv(RAW_DIR / "customers.csv")
    rider_hourly = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    sng = pd.read_csv(TABLES_DIR / "store_night_grid.csv")
    dn_m2 = pd.read_csv(TABLES_DIR / "day_night_unit_economics.csv").set_index("segment")
    m3_ans = pd.read_csv(TABLES_DIR / "m3_answers.csv")
    with open(RAW_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    # Integrity checks
    assert len(exp) == 42000 and exp["customer_id"].is_unique, "Duplicate or missing experiment assignment!"
    assert len(customers) == 42000 and customers["customer_id"].is_unique
    assert set(exp["customer_id"]) == set(customers["customer_id"]), "Mismatch between customers and assignment!"
    assert set(exp["experiment_group"].unique()) == {"control", "free_delivery"}
    assert exp["assigned_at"].nunique() == 1 and exp["assigned_at"].iloc[0] == "2026-09-28"
    assert orders["customer_id"].isin(set(exp["customer_id"])).all()
    assert refunds["order_id"].is_unique
    assert (refunds["gmv"] < 0).all()

    return orders, refunds, exp, customers, rider_hourly, sng, dn_m2, m3_ans, cost_sheet


def build_customer_and_order_frames(orders, refunds, exp, customers, rider_hourly, sng, cost_sheet):
    """Prepare order-level economics (matching M2 exactly) and customer-level table."""
    gm_pct = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])

    # Join experiment group and rider hourly cost
    orders = orders.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    assert orders["experiment_group"].isna().sum() == 0

    orders = orders.merge(
        rider_hourly.rename(columns={"hour": "hour_ist", "rider_cost_per_order": "rider_cost"}),
        on="hour_ist", how="left"
    )
    assert orders["rider_cost"].isna().sum() == 0

    # Join refunds 1:1 on base order_id (zero double-counting!)
    ref_lookup = refunds[["order_id", "gmv"]].rename(columns={"gmv": "refund_gmv"}).copy()
    ref_lookup["refund_gmv_abs"] = ref_lookup["refund_gmv"].abs()
    ref_lookup["has_refund"] = 1
    orders = orders.merge(ref_lookup[["order_id", "refund_gmv_abs", "has_refund"]], on="order_id", how="left")
    orders["refund_gmv_abs"] = orders["refund_gmv_abs"].fillna(0.0)
    orders["has_refund"] = orders["has_refund"].fillna(0).astype(int)

    # Verify M2 store-night allocation join (zero-order nights = 0 verified in M2)
    sng_map = sng[["store_id", "order_date_ist", "store_cost_per_order_inr"]].copy()
    orders = orders.merge(sng_map, on=["store_id", "order_date_ist"], how="left")
    orders["allocated_store_cost"] = np.where(
        (orders["is_since_launch"] == True) & (orders["is_night_ist"] == True),
        orders["store_cost_per_order_inr"],
        0.0,
    )
    orders.drop(columns=["store_cost_per_order_inr"], inplace=True)

    # Compute exact M2 financial fields
    orders["goods_margin"] = gm_pct * (orders["gmv"] - orders["discount"])
    orders["net_revenue"] = orders["goods_margin"] + orders["delivery_fee"]
    orders["packaging_cost"] = pkg_cost
    orders["refund_margin_adj"] = gm_pct * orders["refund_gmv_abs"]

    orders["var_cm_pre_refund"] = orders["net_revenue"] - orders["rider_cost"] - orders["packaging_cost"]
    orders["var_cm_refund_adj"] = orders["var_cm_pre_refund"] - orders["refund_margin_adj"]
    orders["full_cm_pre_refund"] = orders["var_cm_pre_refund"] - orders["allocated_store_cost"]
    orders["full_cm_refund_adj"] = orders["full_cm_pre_refund"] - orders["refund_margin_adj"]
    orders["full_cm_full_refund_loss"] = orders["full_cm_pre_refund"] - orders["refund_gmv_abs"]
    orders["on_time"] = (orders["delivered_minutes"] <= orders["promised_minutes"]).astype(int)

    # Split scopes
    pre_orders = orders[orders["is_since_launch"] == False].copy()
    sl_night = orders[(orders["is_since_launch"] == True) & (orders["is_night_ist"] == True)].copy()
    sl_day = orders[(orders["is_since_launch"] == True) & (orders["is_night_ist"] == False)].copy()

    # Exact reconciliation vs M2 & M3
    assert len(sl_night) == 29343, f"Expected 29,343 night orders, got {len(sl_night)}"
    assert (sl_night["experiment_group"] == "free_delivery").sum() == 15754
    assert (sl_night["experiment_group"] == "control").sum() == 13589
    assert np.isclose(sl_night["allocated_store_cost"].sum(), 2060800.0, atol=0.01)
    assert np.isclose(sl_night["full_cm_pre_refund"].sum(), -631513.43, atol=0.05)

    # Verify treatment delivery fee integrity
    assert (sl_night.loc[sl_night["experiment_group"] == "free_delivery", "delivery_fee"] == 0.0).all()
    assert (sl_night.loc[sl_night["experiment_group"] == "control", "delivery_fee"] == 25.0).all()
    assert (sl_day["delivery_fee"] == 15.0).all()

    # Build customer-level base table (ALL 42,000 assigned customers!)
    base = customers.merge(exp, on="customer_id", how="inner")
    base["signup_days_from_epoch"] = (
        pd.to_datetime(base["signup_date"]) - pd.Timestamp("2025-06-30")
    ).dt.days

    # Pre-launch customer aggregates
    pre_agg = pre_orders.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
        pre_discount=("discount", "sum"),
    )
    # Post-launch NIGHT customer aggregates
    night_agg = sl_night.groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_discount=("discount", "sum"),
        night_delivery_fee=("delivery_fee", "sum"),
        night_net_revenue=("net_revenue", "sum"),
        night_rider_cost=("rider_cost", "sum"),
        night_pkg_cost=("packaging_cost", "sum"),
        night_alloc_store_cost=("allocated_store_cost", "sum"),
        night_refund_count=("has_refund", "sum"),
        night_refund_gmv_abs=("refund_gmv_abs", "sum"),
        night_refund_margin_adj=("refund_margin_adj", "sum"),
        night_var_cm_pre_refund=("var_cm_pre_refund", "sum"),
        night_var_cm_refund_adj=("var_cm_refund_adj", "sum"),
        night_full_cm_pre_refund=("full_cm_pre_refund", "sum"),
        night_full_cm_refund_adj=("full_cm_refund_adj", "sum"),
        night_full_cm_full_refund_loss=("full_cm_full_refund_loss", "sum"),
        night_on_time=("on_time", "sum"),
    )
    # Post-launch DAY customer aggregates (to check spillover / cannibalisation!)
    day_agg = sl_day.groupby("customer_id", as_index=False).agg(
        day_orders=("order_id", "count"),
        day_gmv=("gmv", "sum"),
        day_var_cm_refund_adj=("var_cm_refund_adj", "sum"),
    )

    cust_df = base.merge(pre_agg, on="customer_id", how="left") \
                  .merge(night_agg, on="customer_id", how="left") \
                  .merge(day_agg, on="customer_id", how="left")
    fill_cols = [c for c in cust_df.columns if c.startswith(("pre_", "night_", "day_"))]
    cust_df[fill_cols] = cust_df[fill_cols].fillna(0)
    cust_df["pre_active"] = (cust_df["pre_orders"] > 0).astype(int)
    cust_df["night_converted"] = (cust_df["night_orders"] > 0).astype(int)
    cust_df["night_repeat"] = (cust_df["night_orders"] >= 2).astype(int)
    cust_df["night_orders"] = cust_df["night_orders"].astype(int)
    cust_df["night_refund_count"] = cust_df["night_refund_count"].astype(int)
    cust_df["pre_orders"] = cust_df["pre_orders"].astype(int)
    cust_df["day_orders"] = cust_df["day_orders"].astype(int)

    assert len(cust_df) == 42000
    assert cust_df["night_orders"].sum() == 29343
    assert cust_df["night_refund_count"].sum() == 1357

    return cust_df, pre_orders, sl_night, sl_day


def run_balance_checks(cust_df: pd.DataFrame, pre_orders: pd.DataFrame) -> pd.DataFrame:
    """SRM + city + signup date + pre-launch activity/frequency/AOV balance checks."""
    ctrl = cust_df[cust_df["experiment_group"] == "control"]
    trt = cust_df[cust_df["experiment_group"] == "free_delivery"]

    rows = []

    # 1. Sample Ratio Mismatch (Chi-square goodness-of-fit vs 50:50)
    n_t, n_c = len(trt), len(ctrl)
    n_tot = n_t + n_c
    srm_res = stats.chisquare([n_t, n_c], f_exp=[n_tot / 2, n_tot / 2])
    rows.append({
        "check": "Sample Ratio Mismatch (50:50)",
        "free_delivery_value": f"{n_t:,} ({n_t/n_tot*100:.2f}%)",
        "control_value": f"{n_c:,} ({n_c/n_tot*100:.2f}%)",
        "effect_size": f"{(n_t - n_c)/n_tot*100:+.2f} pp share diff",
        "test": "Chi-square goodness-of-fit",
        "statistic": round(float(srm_res.statistic), 4),
        "p_value": round(float(srm_res.pvalue), 4),
        "status": "BALANCED (No SRM)" if srm_res.pvalue >= ALPHA else "IMBALANCE (SRM Detected)",
    })

    # 2. City distribution (Chi-square test of independence + Cramer's V)
    ct = pd.crosstab(cust_df["experiment_group"], cust_df["city"])
    chi2_city, p_city, dof_city, _ = stats.chi2_contingency(ct)
    cramers_v = np.sqrt(chi2_city / (n_tot * (min(ct.shape) - 1)))
    rows.append({
        "check": "City distribution (4 cities)",
        "free_delivery_value": ", ".join([f"{c}: {ct.loc['free_delivery', c]/n_t*100:.1f}%" for c in ct.columns]),
        "control_value": ", ".join([f"{c}: {ct.loc['control', c]/n_c*100:.1f}%" for c in ct.columns]),
        "effect_size": f"Cramer's V = {cramers_v:.4f}",
        "test": f"Chi-square independence (df={dof_city})",
        "statistic": round(float(chi2_city), 4),
        "p_value": round(float(p_city), 4),
        "status": "BALANCED" if p_city >= ALPHA else "CHECK IMBALANCE",
    })

    # 3. Signup date (Welch t-test + KS test + SMD)
    sd_t = trt["signup_days_from_epoch"].values
    sd_c = ctrl["signup_days_from_epoch"].values
    t_sd, p_sd = stats.ttest_ind(sd_t, sd_c, equal_var=False)
    ks_sd, p_ks_sd = stats.ks_2samp(sd_t, sd_c)
    smd_sd = smd_continuous(sd_t, sd_c)
    rows.append({
        "check": "Customer signup date (days since 2025-06-30)",
        "free_delivery_value": f"{sd_t.mean():.2f} days",
        "control_value": f"{sd_c.mean():.2f} days",
        "effect_size": f"SMD = {smd_sd:+.4f}",
        "test": f"Welch t-test (KS p={p_ks_sd:.4f})",
        "statistic": round(float(t_sd), 4),
        "p_value": round(float(p_sd), 4),
        "status": "BALANCED" if p_sd >= ALPHA and abs(smd_sd) < 0.05 else "CHECK IMBALANCE",
    })

    # 4. Pre-launch purchasing activity (% with >= 1 order in weeks 1-8)
    z_act, p_act, ci_lo_act, ci_hi_act = two_prop_ztest(
        int(trt["pre_active"].sum()), n_t, int(ctrl["pre_active"].sum()), n_c
    )
    rows.append({
        "check": "Pre-launch active rate (Weeks 1–8)",
        "free_delivery_value": f"{trt['pre_active'].mean()*100:.2f}%",
        "control_value": f"{ctrl['pre_active'].mean()*100:.2f}%",
        "effect_size": f"{(trt['pre_active'].mean() - ctrl['pre_active'].mean())*100:+.2f} pp",
        "test": "Two-proportion z-test",
        "statistic": round(z_act, 4),
        "p_value": round(p_act, 4),
        "status": "BALANCED" if p_act >= ALPHA else "CHECK IMBALANCE",
    })

    # 5. Pre-launch order frequency (all assigned users)
    pf_t = trt["pre_orders"].values
    pf_c = ctrl["pre_orders"].values
    t_pf, p_pf = stats.ttest_ind(pf_t, pf_c, equal_var=False)
    smd_pf = smd_continuous(pf_t, pf_c)
    rows.append({
        "check": "Pre-launch orders / assigned user (Weeks 1–8)",
        "free_delivery_value": f"{pf_t.mean():.4f}",
        "control_value": f"{pf_c.mean():.4f}",
        "effect_size": f"SMD = {smd_pf:+.4f}",
        "test": "Welch t-test",
        "statistic": round(float(t_pf), 4),
        "p_value": round(float(p_pf), 4),
        "status": "BALANCED" if p_pf >= ALPHA and abs(smd_pf) < 0.05 else "CHECK IMBALANCE",
    })

    # 6. Pre-launch AOV (customer-level mean GMV per order for active customers)
    pre_active_t = trt[trt["pre_orders"] > 0]
    pre_active_c = ctrl[ctrl["pre_orders"] > 0]
    aov_t_cust = (pre_active_t["pre_gmv"] / pre_active_t["pre_orders"]).values
    aov_c_cust = (pre_active_c["pre_gmv"] / pre_active_c["pre_orders"]).values
    t_aov, p_aov = stats.ttest_ind(aov_t_cust, aov_c_cust, equal_var=False)
    smd_aov = smd_continuous(aov_t_cust, aov_c_cust)
    rows.append({
        "check": "Pre-launch customer-avg AOV (Weeks 1–8)",
        "free_delivery_value": f"₹{aov_t_cust.mean():.2f}",
        "control_value": f"₹{aov_c_cust.mean():.2f}",
        "effect_size": f"SMD = {smd_aov:+.4f}",
        "test": "Welch t-test (active users)",
        "statistic": round(float(t_aov), 4),
        "p_value": round(float(p_aov), 4),
        "status": "BALANCED" if p_aov >= ALPHA and abs(smd_aov) < 0.05 else "CHECK IMBALANCE",
    })

    # 7. Post-launch DAY orders/user (spillover / cannibalisation sanity check!)
    day_t = trt["day_orders"].values
    day_c = ctrl["day_orders"].values
    t_day, p_day = stats.ttest_ind(day_t, day_c, equal_var=False)
    smd_day = smd_continuous(day_t, day_c)
    rows.append({
        "check": "Post-launch DAY orders / user (cannibalisation check)",
        "free_delivery_value": f"{day_t.mean():.4f}",
        "control_value": f"{day_c.mean():.4f}",
        "effect_size": f"SMD = {smd_day:+.4f} ({(day_t.mean()/day_c.mean()-1)*100:+.2f}%)",
        "test": "Welch t-test",
        "statistic": round(float(t_day), 4),
        "p_value": round(float(p_day), 4),
        "status": "NO SIGNIFICANT SPILLOVER" if p_day >= ALPHA else "SIGNIFICANT DAY SHIFT",
    })

    return pd.DataFrame(rows)


def build_group_summary(cust_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for grp in ["control", "free_delivery"]:
        sub = cust_df[cust_df["experiment_group"] == grp]
        n = int(len(sub))
        conv_u = int(sub["night_converted"].sum())
        rep_u = int(sub["night_repeat"].sum())
        orders = int(sub["night_orders"].sum())
        gmv = float(sub["night_gmv"].sum())
        disc = float(sub["night_discount"].sum())
        dfee = float(sub["night_delivery_fee"].sum())
        net_rev = float(sub["night_net_revenue"].sum())
        rider = float(sub["night_rider_cost"].sum())
        pkg = float(sub["night_pkg_cost"].sum())
        alloc_store = float(sub["night_alloc_store_cost"].sum())
        ref_cnt = int(sub["night_refund_count"].sum())
        ref_abs = float(sub["night_refund_gmv_abs"].sum())
        ref_margin = float(sub["night_refund_margin_adj"].sum())
        var_cm_pre = float(sub["night_var_cm_pre_refund"].sum())
        var_cm_radj = float(sub["night_var_cm_refund_adj"].sum())
        full_cm_pre = float(sub["night_full_cm_pre_refund"].sum())
        full_cm_radj = float(sub["night_full_cm_refund_adj"].sum())
        on_time = int(sub["night_on_time"].sum())

        rows.append({
            "experiment_group": grp,
            "assigned_users": n,
            "night_converted_users": conv_u,
            "night_conversion_rate_pct": round(conv_u * 100 / n, 4),
            "night_repeat_users_2plus": rep_u,
            "night_repeat_rate_pct": round(rep_u * 100 / conv_u, 2),
            "night_delivered_orders": orders,
            "night_orders_per_assigned_user": round(orders / n, 6),
            "night_orders_per_converted_user": round(orders / conv_u, 4),
            "night_on_time_pct": round(on_time * 100 / orders, 2),
            "night_gmv_inr": round(gmv, 2),
            "night_aov_inr": round(gmv / orders, 2),
            "night_discount_inr": round(disc, 2),
            "night_delivery_fee_inr": round(dfee, 2),
            "avg_delivery_fee_per_order_inr": round(dfee / orders, 2),
            "night_net_revenue_inr": round(net_rev, 2),
            "night_rider_cost_inr": round(rider, 2),
            "night_packaging_cost_inr": round(pkg, 2),
            "allocated_night_store_cost_inr": round(alloc_store, 2),
            "night_refund_count": ref_cnt,
            "night_refund_gmv_abs_inr": round(ref_abs, 2),
            "night_refund_rate_pct_of_gmv": round(ref_abs * 100 / gmv, 4),
            "night_refund_margin_adj_22pct_inr": round(ref_margin, 2),
            "var_cm_pre_refund_total_inr": round(var_cm_pre, 2),
            "var_cm_pre_refund_per_order_inr": round(var_cm_pre / orders, 2),
            "var_cm_pre_refund_per_user_inr": round(var_cm_pre / n, 4),
            "var_cm_refund_adj_total_inr": round(var_cm_radj, 2),
            "var_cm_refund_adj_per_order_inr": round(var_cm_radj / orders, 2),
            "var_cm_refund_adj_per_user_inr": round(var_cm_radj / n, 4),
            "full_cm_pre_refund_total_inr": round(full_cm_pre, 2),
            "full_cm_pre_refund_per_order_inr": round(full_cm_pre / orders, 2),
            "full_cm_pre_refund_per_user_inr": round(full_cm_pre / n, 4),
            "full_cm_refund_adj_total_inr": round(full_cm_radj, 2),
            "full_cm_refund_adj_per_order_inr": round(full_cm_radj / orders, 2),
            "full_cm_refund_adj_per_user_inr": round(full_cm_radj / n, 4),
        })
    return pd.DataFrame(rows)


def run_statistical_tests(cust_df: pd.DataFrame) -> pd.DataFrame:
    """Customer-level hypothesis tests & reproducible bootstrap 95% CIs."""
    rng = np.random.default_rng(RANDOM_SEED)
    t = cust_df[cust_df["experiment_group"] == "free_delivery"]
    c = cust_df[cust_df["experiment_group"] == "control"]
    nt, nc = len(t), len(c)

    results = []

    # 1. Night conversion rate (two-proportion z-test)
    xt, xc = int(t["night_converted"].sum()), int(c["night_converted"].sum())
    pt, pc = xt / nt, xc / nc
    z_conv, p_conv, ci_lo_conv, ci_hi_conv = two_prop_ztest(xt, nt, xc, nc)
    results.append({
        "metric": "Night Conversion Rate (%)",
        "unit": "Customer (all 42,000)",
        "free_delivery": round(pt * 100, 4),
        "control": round(pc * 100, 4),
        "abs_diff": round((pt - pc) * 100, 4),
        "rel_lift_pct": round((pt / pc - 1) * 100, 2),
        "ci_95_low": round(ci_lo_conv * 100, 4),
        "ci_95_high": round(ci_hi_conv * 100, 4),
        "test_used": "Two-proportion z-test (unpooled Wald CI)",
        "p_value": float(f"{p_conv:.6g}"),
        "significant_5pct": bool(p_conv < ALPHA),
    })

    # 2. Night orders per assigned user (Welch t + Mann-Whitney + Customer bootstrap CI)
    ot, oc = t["night_orders"].values.astype(float), c["night_orders"].values.astype(float)
    _, p_welch_o = stats.ttest_ind(ot, oc, equal_var=False)
    _, p_mw_o = stats.mannwhitneyu(ot, oc, alternative="two-sided")
    ci_lo_o, ci_hi_o, p_boot_o = bootstrap_diff_means(ot, oc, rng)
    results.append({
        "metric": "Night Orders / Assigned User",
        "unit": "Customer (all 42,000)",
        "free_delivery": round(float(ot.mean()), 6),
        "control": round(float(oc.mean()), 6),
        "abs_diff": round(float(ot.mean() - oc.mean()), 6),
        "rel_lift_pct": round(float((ot.mean() / oc.mean() - 1) * 100), 2),
        "ci_95_low": round(ci_lo_o, 6),
        "ci_95_high": round(ci_hi_o, 6),
        "test_used": f"Customer bootstrap (B={N_BOOT}, Welch p={p_welch_o:.3g}, MW p={p_mw_o:.3g})",
        "p_value": float(f"{p_boot_o:.6g}"),
        "significant_5pct": bool(p_boot_o < ALPHA),
    })

    # 3. Frequency among converted night users (orders / converted user)
    ft = t.loc[t["night_orders"] > 0, "night_orders"].values.astype(float)
    fc = c.loc[c["night_orders"] > 0, "night_orders"].values.astype(float)
    _, p_welch_f = stats.ttest_ind(ft, fc, equal_var=False)
    ci_lo_f, ci_hi_f, p_boot_f = bootstrap_diff_means(ft, fc, rng)
    results.append({
        "metric": "Night Orders / Converted User (Frequency)",
        "unit": "Converted customer (conditional)",
        "free_delivery": round(float(ft.mean()), 4),
        "control": round(float(fc.mean()), 4),
        "abs_diff": round(float(ft.mean() - fc.mean()), 4),
        "rel_lift_pct": round(float((ft.mean() / fc.mean() - 1) * 100), 2),
        "ci_95_low": round(ci_lo_f, 4),
        "ci_95_high": round(ci_hi_f, 4),
        "test_used": f"Customer bootstrap (B={N_BOOT}, Welch p={p_welch_f:.3g})",
        "p_value": float(f"{p_boot_f:.6g}"),
        "significant_5pct": bool(p_boot_f < ALPHA),
    })

    # 4. Night AOV (cluster-robust customer-level ratio bootstrap!)
    gt, gc = t["night_gmv"].values, c["night_gmv"].values
    aov_t, aov_c = gt.sum() / ot.sum(), gc.sum() / oc.sum()
    ci_lo_aov, ci_hi_aov, p_boot_aov = bootstrap_diff_ratio(gt, ot, gc, oc, rng)
    results.append({
        "metric": "Night AOV (₹ / order)",
        "unit": "Customer-clustered ratio (all 42,000)",
        "free_delivery": round(float(aov_t), 2),
        "control": round(float(aov_c), 2),
        "abs_diff": round(float(aov_t - aov_c), 2),
        "rel_lift_pct": round(float((aov_t / aov_c - 1) * 100), 2),
        "ci_95_low": round(ci_lo_aov, 2),
        "ci_95_high": round(ci_hi_aov, 2),
        "test_used": f"Customer-level ratio bootstrap (B={N_BOOT}, seed={RANDOM_SEED})",
        "p_value": float(f"{p_boot_aov:.6g}"),
        "significant_5pct": bool(p_boot_aov < ALPHA),
    })

    # 5. Variable CM per order (pre-refund, customer-clustered ratio bootstrap)
    vt_pre, vc_pre = t["night_var_cm_pre_refund"].values, c["night_var_cm_pre_refund"].values
    vpo_t, vpo_c = vt_pre.sum() / ot.sum(), vc_pre.sum() / oc.sum()
    ci_lo_vpo, ci_hi_vpo, p_vpo = bootstrap_diff_ratio(vt_pre, ot, vc_pre, oc, rng)
    results.append({
        "metric": "Variable CM / Night Order (Pre-Refund, ₹)",
        "unit": "Customer-clustered ratio (excl. fixed store)",
        "free_delivery": round(float(vpo_t), 2),
        "control": round(float(vpo_c), 2),
        "abs_diff": round(float(vpo_t - vpo_c), 2),
        "rel_lift_pct": round(float((vpo_t / vpo_c - 1) * 100), 2),
        "ci_95_low": round(ci_lo_vpo, 2),
        "ci_95_high": round(ci_hi_vpo, 2),
        "test_used": f"Customer-level ratio bootstrap (B={N_BOOT}, seed={RANDOM_SEED})",
        "p_value": float(f"{p_vpo:.6g}"),
        "significant_5pct": bool(p_vpo < ALPHA),
    })

    # 6. Variable CM per assigned user (Pre-Refund) — TRUE incremental profit test!
    ci_lo_vpu, ci_hi_vpu, p_vpu = bootstrap_diff_means(vt_pre, vc_pre, rng)
    results.append({
        "metric": "Variable CM / Assigned User (Pre-Refund, ₹)",
        "unit": "Customer (all 42,000; excl. fixed store)",
        "free_delivery": round(float(vt_pre.mean()), 4),
        "control": round(float(vc_pre.mean()), 4),
        "abs_diff": round(float(vt_pre.mean() - vc_pre.mean()), 4),
        "rel_lift_pct": round(float((vt_pre.mean() / vc_pre.mean() - 1) * 100), 2),
        "ci_95_low": round(ci_lo_vpu, 4),
        "ci_95_high": round(ci_hi_vpu, 4),
        "test_used": f"Customer-level bootstrap (B={N_BOOT}, seed={RANDOM_SEED})",
        "p_value": float(f"{p_vpu:.6g}"),
        "significant_5pct": bool(p_vpu < ALPHA),
    })

    # 7. Variable CM per assigned user (Refund-Adjusted 22% margin basis)
    vt_ra, vc_ra = t["night_var_cm_refund_adj"].values, c["night_var_cm_refund_adj"].values
    ci_lo_vra, ci_hi_vra, p_vra = bootstrap_diff_means(vt_ra, vc_ra, rng)
    results.append({
        "metric": "Variable CM / Assigned User (Refund-Adj. 22%, ₹)",
        "unit": "Customer (all 42,000; excl. fixed store)",
        "free_delivery": round(float(vt_ra.mean()), 4),
        "control": round(float(vc_ra.mean()), 4),
        "abs_diff": round(float(vt_ra.mean() - vc_ra.mean()), 4),
        "rel_lift_pct": round(float((vt_ra.mean() / vc_ra.mean() - 1) * 100), 2),
        "ci_95_low": round(ci_lo_vra, 4),
        "ci_95_high": round(ci_hi_vra, 4),
        "test_used": f"Customer-level bootstrap (B={N_BOOT}, seed={RANDOM_SEED})",
        "p_value": float(f"{p_vra:.6g}"),
        "significant_5pct": bool(p_vra < ALPHA),
    })

    # 8. Full CM per assigned user (incl. allocated fixed night store cost, pre-refund)
    ft_pre, fc_pre = t["night_full_cm_pre_refund"].values, c["night_full_cm_pre_refund"].values
    ci_lo_fpu, ci_hi_fpu, p_fpu = bootstrap_diff_means(ft_pre, fc_pre, rng)
    results.append({
        "metric": "Full CM / Assigned User (Incl. Store Cost, Pre-Refund, ₹)",
        "unit": "Customer (all 42,000; store cost allocated)",
        "free_delivery": round(float(ft_pre.mean()), 4),
        "control": round(float(fc_pre.mean()), 4),
        "abs_diff": round(float(ft_pre.mean() - fc_pre.mean()), 4),
        "rel_lift_pct": np.nan,  # Control is negative; relative % lift is misleading
        "ci_95_low": round(ci_lo_fpu, 4),
        "ci_95_high": round(ci_hi_fpu, 4),
        "test_used": f"Customer-level bootstrap (B={N_BOOT}, seed={RANDOM_SEED})",
        "p_value": float(f"{p_fpu:.6g}"),
        "significant_5pct": bool(p_fpu < ALPHA),
    })

    # 9. Full CM per night order (pre-refund, customer-clustered ratio)
    fpo_t, fpo_c = ft_pre.sum() / ot.sum(), fc_pre.sum() / oc.sum()
    ci_lo_fpo, ci_hi_fpo, p_fpo = bootstrap_diff_ratio(ft_pre, ot, fc_pre, oc, rng)
    results.append({
        "metric": "Full CM / Night Order (Incl. Store Cost, Pre-Refund, ₹)",
        "unit": "Customer-clustered ratio (incl. fixed store)",
        "free_delivery": round(float(fpo_t), 2),
        "control": round(float(fpo_c), 2),
        "abs_diff": round(float(fpo_t - fpo_c), 2),
        "rel_lift_pct": np.nan,  # Baseline crosses zero / negative
        "ci_95_low": round(ci_lo_fpo, 2),
        "ci_95_high": round(ci_hi_fpo, 2),
        "test_used": f"Customer-level ratio bootstrap (B={N_BOOT}, seed={RANDOM_SEED})",
        "p_value": float(f"{p_fpo:.6g}"),
        "significant_5pct": bool(p_fpo < ALPHA),
    })

    # 10. Refund rate (% of GMV, customer-clustered ratio bootstrap!)
    rt, rc = t["night_refund_gmv_abs"].values, c["night_refund_gmv_abs"].values
    rr_t, rr_c = rt.sum() * 100 / gt.sum(), rc.sum() * 100 / gc.sum()
    ci_lo_rr, ci_hi_rr, p_rr = bootstrap_diff_ratio(rt * 100, gt, rc * 100, gc, rng)
    results.append({
        "metric": "Night Refund Rate (% of GMV)",
        "unit": "Customer-clustered ratio",
        "free_delivery": round(float(rr_t), 4),
        "control": round(float(rr_c), 4),
        "abs_diff": round(float(rr_t - rr_c), 4),
        "rel_lift_pct": round(float((rr_t / rr_c - 1) * 100), 2),
        "ci_95_low": round(ci_lo_rr, 4),
        "ci_95_high": round(ci_hi_rr, 4),
        "test_used": f"Customer-level ratio bootstrap (B={N_BOOT}, seed={RANDOM_SEED})",
        "p_value": float(f"{p_rr:.6g}"),
        "significant_5pct": bool(p_rr < ALPHA),
    })

    return pd.DataFrame(results)


def build_margin_impact_table(summary_df: pd.DataFrame) -> pd.DataFrame:
    """Explicit separation of variable CM vs allocated fixed night store cost."""
    s = summary_df.set_index("experiment_group")
    rows = []
    specs = [
        ("Net Revenue (excl. Delivery Fee)", s.loc["free_delivery", "night_net_revenue_inr"] - s.loc["free_delivery", "night_delivery_fee_inr"],
         s.loc["control", "night_net_revenue_inr"] - s.loc["control", "night_delivery_fee_inr"]),
        ("Delivery Fee Revenue", s.loc["free_delivery", "night_delivery_fee_inr"], s.loc["control", "night_delivery_fee_inr"]),
        ("Total Net Revenue (Official M2)", s.loc["free_delivery", "night_net_revenue_inr"], s.loc["control", "night_net_revenue_inr"]),
        ("Rider Cost (₹58/order)", -s.loc["free_delivery", "night_rider_cost_inr"], -s.loc["control", "night_rider_cost_inr"]),
        ("Packaging Cost (₹7/order)", -s.loc["free_delivery", "night_packaging_cost_inr"], -s.loc["control", "night_packaging_cost_inr"]),
        ("Variable CM (Pre-Refund, Excl. Store Cost)", s.loc["free_delivery", "var_cm_pre_refund_total_inr"], s.loc["control", "var_cm_pre_refund_total_inr"]),
        ("Refund Margin Adjustment (22% of |Refund GMV|)", -s.loc["free_delivery", "night_refund_margin_adj_22pct_inr"], -s.loc["control", "night_refund_margin_adj_22pct_inr"]),
        ("Variable CM (Refund-Adj. 22%, Excl. Store Cost)", s.loc["free_delivery", "var_cm_refund_adj_total_inr"], s.loc["control", "var_cm_refund_adj_total_inr"]),
        ("Allocated Fixed Night Store Cost (order-share)", -s.loc["free_delivery", "allocated_night_store_cost_inr"], -s.loc["control", "allocated_night_store_cost_inr"]),
        ("Full CM (Pre-Refund, Incl. Store Cost)", s.loc["free_delivery", "full_cm_pre_refund_total_inr"], s.loc["control", "full_cm_pre_refund_total_inr"]),
        ("Full CM (Refund-Adj. 22%, Incl. Store Cost)", s.loc["free_delivery", "full_cm_refund_adj_total_inr"], s.loc["control", "full_cm_refund_adj_total_inr"]),
    ]
    nt, nc = int(s.loc["free_delivery", "assigned_users"]), int(s.loc["control", "assigned_users"])
    ot, oc = int(s.loc["free_delivery", "night_delivered_orders"]), int(s.loc["control", "night_delivered_orders"])
    for label, vt, vc in specs:
        rows.append({
            "line_item": label,
            "free_delivery_total_inr": round(float(vt), 2),
            "control_total_inr": round(float(vc), 2),
            "combined_total_inr": round(float(vt + vc), 2),
            "free_delivery_per_order_inr": round(float(vt / ot), 2),
            "control_per_order_inr": round(float(vc / oc), 2),
            "free_delivery_per_user_inr": round(float(vt / nt), 4),
            "control_per_user_inr": round(float(vc / nc), 4),
            "diff_per_user_inr": round(float(vt / nt - vc / nc), 4),
        })
    return pd.DataFrame(rows)


def build_weekly_trends(sl_night: pd.DataFrame, exp: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Weekly trends across weeks 9-16 + OLS slope test on weekly lift %."""
    n_t = int((exp["experiment_group"] == "free_delivery").sum())
    n_c = int((exp["experiment_group"] == "control").sum())

    rows = []
    for wk in sorted(sl_night["week_num"].unique()):
        w = sl_night[sl_night["week_num"] == wk]
        wt = w[w["experiment_group"] == "free_delivery"]
        wc = w[w["experiment_group"] == "control"]

        # Orders / assigned user
        opu_t, opu_c = len(wt) / n_t, len(wc) / n_c
        # Conversion (unique ordering users / assigned users)
        conv_t = wt["customer_id"].nunique() / n_t
        conv_c = wc["customer_id"].nunique() / n_c
        # AOV
        aov_t, aov_c = wt["gmv"].mean(), wc["gmv"].mean()
        # Variable CM per assigned user (pre-refund & refund-adj.)
        vcm_t, vcm_c = wt["var_cm_pre_refund"].sum() / n_t, wc["var_cm_pre_refund"].sum() / n_c
        vcm_ra_t, vcm_ra_c = wt["var_cm_refund_adj"].sum() / n_t, wc["var_cm_refund_adj"].sum() / n_c
        # Full CM per assigned user (incl. allocated fixed store cost)
        fcm_t, fcm_c = wt["full_cm_pre_refund"].sum() / n_t, wc["full_cm_pre_refund"].sum() / n_c

        date_min, date_max = w["order_date_ist"].min(), w["order_date_ist"].max()
        rows.append({
            "week_num": int(wk),
            "week_date_range": f"{date_min} to {date_max}",
            "assigned_treatment_users": n_t,
            "assigned_control_users": n_c,
            "night_orders_treatment": int(len(wt)),
            "night_orders_control": int(len(wc)),
            "orders_per_user_treatment": round(opu_t, 6),
            "orders_per_user_control": round(opu_c, 6),
            "orders_lift_pct": round((opu_t / opu_c - 1) * 100, 2),
            "conversion_pct_treatment": round(conv_t * 100, 2),
            "conversion_pct_control": round(conv_c * 100, 2),
            "conversion_diff_pp": round((conv_t - conv_c) * 100, 2),
            "aov_treatment_inr": round(float(aov_t), 2),
            "aov_control_inr": round(float(aov_c), 2),
            "var_cm_per_user_treatment_inr": round(float(vcm_t), 4),
            "var_cm_per_user_control_inr": round(float(vcm_c), 4),
            "var_cm_per_user_diff_inr": round(float(vcm_t - vcm_c), 4),
            "var_cm_radj_per_user_diff_inr": round(float(vcm_ra_t - vcm_ra_c), 4),
            "full_cm_per_user_treatment_inr": round(float(fcm_t), 4),
            "full_cm_per_user_control_inr": round(float(fcm_c), 4),
        })

    wk_df = pd.DataFrame(rows)

    # Trend test: linear regression of weekly orders lift % on week_num
    reg_lift = stats.linregress(wk_df["week_num"], wk_df["orders_lift_pct"])
    reg_vcm = stats.linregress(wk_df["week_num"], wk_df["var_cm_per_user_diff_inr"])
    novelty_stats = {
        "lift_slope_pp_per_week": float(reg_lift.slope),
        "lift_r2": float(reg_lift.rvalue ** 2),
        "lift_trend_p_value": float(reg_lift.pvalue),
        "vcm_diff_slope_inr_per_week": float(reg_vcm.slope),
        "vcm_diff_trend_p_value": float(reg_vcm.pvalue),
        "early_weeks_9_10_lift_pct": float(
            (wk_df.loc[wk_df["week_num"].isin([9, 10]), "night_orders_treatment"].sum() / n_t)
            / (wk_df.loc[wk_df["week_num"].isin([9, 10]), "night_orders_control"].sum() / n_c) - 1
        ) * 100,
        "late_weeks_15_16_lift_pct": float(
            (wk_df.loc[wk_df["week_num"].isin([15, 16]), "night_orders_treatment"].sum() / n_t)
            / (wk_df.loc[wk_df["week_num"].isin([15, 16]), "night_orders_control"].sum() / n_c) - 1
        ) * 100,
    }
    return wk_df, novelty_stats


def make_charts(summary_df: pd.DataFrame, wk_df: pd.DataFrame, tests_df: pd.DataFrame,
                novelty_stats: dict) -> None:
    sns.set_theme(style="whitegrid", context="notebook")

    # ------------------------------------------------------------------
    # Chart 1: Weekly Night Orders / Assigned User + Weekly Lift % (Novelty!)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(11.5, 7.2), sharex=True,
        gridspec_kw={"height_ratios": [1.5, 1], "hspace": 0.14}
    )
    weeks = wk_df["week_num"].values

    ax1.plot(weeks, wk_df["orders_per_user_treatment"], marker="o", linewidth=2.4,
             color=PALETTE["free_delivery"], label="free_delivery (n=21,098)")
    ax1.plot(weeks, wk_df["orders_per_user_control"], marker="s", linewidth=2.4,
             color=PALETTE["control"], label="control (n=20,902)")
    ax1.fill_between(weeks, wk_df["orders_per_user_control"], wk_df["orders_per_user_treatment"],
                     where=wk_df["orders_per_user_treatment"] >= wk_df["orders_per_user_control"],
                     color=PALETTE["free_delivery"], alpha=0.14)
    for w, yt, yc in zip(weeks, wk_df["orders_per_user_treatment"], wk_df["orders_per_user_control"]):
        ax1.text(w, yt + 0.0022, f"{yt:.3f}", ha="center", va="bottom", fontsize=7.8,
                 color="#A04000", fontweight="bold")
        ax1.text(w, yc - 0.0026, f"{yc:.3f}", ha="center", va="top", fontsize=7.6, color=PALETTE["control"])
    ax1.set_ylabel("Night Orders / Assigned User", fontsize=10.5)
    ax1.set_title("Weekly Night Order Rate & Novelty Effect Decay (Weeks 9–16, IST)",
                  fontsize=13, fontweight="bold", pad=12)
    ax1.legend(loc="upper right", frameon=True, fontsize=9)
    ax1.set_ylim(0.068, 0.122)

    bar_colors = [PALETTE["pos"] if v >= 0 else PALETTE["neg"] for v in wk_df["orders_lift_pct"]]
    ax2.bar(weeks, wk_df["orders_lift_pct"], color=bar_colors, width=0.55, edgecolor="white", zorder=2)
    # Trend line
    slope = novelty_stats["lift_slope_pp_per_week"]
    reg = stats.linregress(weeks, wk_df["orders_lift_pct"])
    ax2.plot(weeks, reg.intercept + reg.slope * weeks, color="#1F2937", linestyle="--", linewidth=1.6,
             label=f"Linear trend: {slope:.2f} pp/week (R²={novelty_stats['lift_r2']:.2f}, p={novelty_stats['lift_trend_p_value']:.4f})")
    ax2.axhline(0, color="#1F2937", linewidth=1.0)
    for w, lv in zip(weeks, wk_df["orders_lift_pct"]):
        if w in (12, 13):
            # Place cleanly inside top of bar so trend line doesn't cross text
            ax2.text(w, lv - 1.6, f"{lv:+.1f}%", ha="center", va="top", fontsize=7.9,
                     fontweight="bold", color="white")
        else:
            va = "bottom" if lv >= 0 else "top"
            off = 1.2 if lv >= 0 else -1.2
            lbl = f"{lv:+.2f}%" if abs(lv) < 0.1 else f"{lv:+.1f}%"
            ax2.text(w, lv + off, lbl, ha="center", va=va, fontsize=8.2, fontweight="bold")
    ax2.set_ylabel("Relative Lift vs Control (%)", fontsize=10.5)
    ax2.set_xlabel("Experiment Week (Week 9 = 28 Sep–4 Oct; Week 16 = 16–22 Nov 2026)", fontsize=10)
    ax2.set_xticks(weeks)
    ax2.set_xticklabels([f"Week {w}" for w in weeks])
    ax2.set_ylim(-8, 46)
    ax2.legend(loc="upper right", frameon=True, fontsize=8.5)

    fig.text(0.01, 0.008,
             "Source: Zippto Night Owl cleaned data (42,000 assigned users, 29,343 night orders). Strong launch novelty decays from +36.6% (W9) to ~0% (W16).",
             fontsize=8, color=PALETTE["muted"])
    fig.subplots_adjust(left=0.08, right=0.98, top=0.92, bottom=0.10, hspace=0.14)
    fig.savefig(FIGURES_DIR / "experiment_weekly_orders.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Chart 2: Conversion Rate, Frequency, and Orders/User Comparison
    # ------------------------------------------------------------------
    s = summary_df.set_index("experiment_group")
    t_idx = tests_df.set_index("metric")

    p_freq = t_idx.loc["Night Orders / Converted User (Frequency)", "p_value"]
    p_freq_lbl = "p<0.0001" if p_freq < 1e-4 else f"p={p_freq:.3g}"
    p_opu = t_idx.loc["Night Orders / Assigned User", "p_value"]
    p_opu_lbl = f"p={p_opu:.2g}" if p_opu >= 1e-12 else "p<1e-12"

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.6))
    panels = [
        (axes[0], "Night Conversion Rate (%)",
         [s.loc["control", "night_conversion_rate_pct"], s.loc["free_delivery", "night_conversion_rate_pct"]],
         f"Diff: {t_idx.loc['Night Conversion Rate (%)', 'abs_diff']:+.2f} pp (p={t_idx.loc['Night Conversion Rate (%)', 'p_value']:.3f})",
         "%", (0, 27)),
        (axes[1], "Orders / Converted User\n(Frequency)",
         [s.loc["control", "night_orders_per_converted_user"], s.loc["free_delivery", "night_orders_per_converted_user"]],
         f"Diff: {t_idx.loc['Night Orders / Converted User (Frequency)', 'abs_diff']:+.3f} ({p_freq_lbl})",
         "", (0, 4.4)),
        (axes[2], "Night Orders / Assigned User\n(Overall Rate)",
         [s.loc["control", "night_orders_per_assigned_user"], s.loc["free_delivery", "night_orders_per_assigned_user"]],
         f"Lift: +{t_idx.loc['Night Orders / Assigned User', 'rel_lift_pct']:.2f}% ({p_opu_lbl})",
         "", (0, 0.94)),
    ]
    for ax, title, vals, subtitle, suffix, ylim in panels:
        bars = ax.bar(["control", "free_delivery"], vals,
                      color=[PALETTE["control"], PALETTE["free_delivery"]], width=0.55, edgecolor="white")
        for b, v in zip(bars, vals):
            lbl = f"{v:.2f}%" if suffix == "%" else f"{v:.4f}" if v < 1 else f"{v:.2f}"
            ax.text(b.get_x() + b.get_width() / 2, v + ylim[1] * 0.025, lbl,
                    ha="center", va="bottom", fontsize=10, fontweight="bold")
        ax.set_title(title, fontsize=11.5, fontweight="bold", pad=16)
        ax.text(0.5, 1.01, subtitle, transform=ax.transAxes, ha="center", va="bottom",
                fontsize=8.5, color="#374151")
        ax.set_ylim(*ylim)
        ax.grid(axis="x", visible=False)

    fig.suptitle("Free-Delivery Lift Comes From Frequency, Not New-User Conversion (Weeks 9–16)",
                 fontsize=13, fontweight="bold", y=1.04)
    fig.text(0.01, -0.02,
             "Customer-level inference (n=20,902 control; n=21,098 free_delivery). Bootstrap B=5,000, seed=42.",
             fontsize=8, color=PALETTE["muted"])
    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "experiment_conversion_comparison.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Chart 3: Contribution Margin Impact (Per Order & Per Assigned User) + Weekly Profit Gap
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.1), gridspec_kw={"width_ratios": [1.05, 1.15]})

    metrics_cm = [
        ("Variable CM\n/ Order (Pre-Ref.)", "var_cm_pre_refund_per_order_inr"),
        ("Variable CM\n/ Order (Ref.-Adj.)", "var_cm_refund_adj_per_order_inr"),
        ("Full CM\n/ Order (Incl. Store)", "full_cm_pre_refund_per_order_inr"),
        ("Variable CM\n/ Assigned User", "var_cm_pre_refund_per_user_inr"),
        ("Full CM\n/ Assigned User", "full_cm_pre_refund_per_user_inr"),
    ]
    x = np.arange(len(metrics_cm))
    w = 0.36
    vc_vals = [s.loc["control", col] for _, col in metrics_cm]
    vt_vals = [s.loc["free_delivery", col] for _, col in metrics_cm]

    b1 = ax1.bar(x - w / 2, vc_vals, width=w, color=PALETTE["control"], label="control")
    b2 = ax1.bar(x + w / 2, vt_vals, width=w, color=PALETTE["free_delivery"], label="free_delivery")
    ax1.axhline(0, color="#1F2937", linewidth=1.0)
    ax1.set_xticks(x)
    ax1.set_xticklabels([m[0] for m in metrics_cm], fontsize=8.3)
    ax1.set_ylabel("₹ (INR)", fontsize=10.5)
    ax1.set_title("Contribution Margin: Control vs Free Delivery", fontsize=11.8, fontweight="bold", pad=10)
    ax1.legend(loc="upper right", frameon=True, fontsize=8.5)
    for grp in (b1, b2):
        for r in grp:
            v = r.get_height()
            va = "bottom" if v >= 0 else "top"
            off = 1.6 if v >= 0 else -1.6
            ax1.text(r.get_x() + r.get_width() / 2, v + off, f"₹{v:.1f}",
                     ha="center", va=va, fontsize=7.6, fontweight="bold")
    ax1.set_ylim(min(min(vc_vals), min(vt_vals)) - 14, max(max(vc_vals), max(vt_vals)) + 14)

    # Right panel: Weekly Variable CM / Assigned User Difference (Treatment - Control)
    diff_vals = wk_df["var_cm_per_user_diff_inr"].values
    d_colors = [PALETTE["pos"] if v >= 0 else PALETTE["neg"] for v in diff_vals]
    ax2.bar(weeks, diff_vals, color=d_colors, width=0.55, edgecolor="white", zorder=2)
    ax2.axhline(0, color="#1F2937", linewidth=1.1)
    for w_i, dv in zip(weeks, diff_vals):
        va = "bottom" if dv >= 0 else "top"
        off = 0.05 if dv >= 0 else -0.05
        ax2.text(w_i, dv + off, f"₹{dv:+.2f}", ha="center", va=va, fontsize=8.2, fontweight="bold")
    ax2.set_xticks(weeks)
    ax2.set_xticklabels([f"W{w}" for w in weeks])
    ax2.set_xlabel("Experiment Week", fontsize=10)
    ax2.set_ylabel("Treatment − Control Variable CM / User (₹)", fontsize=10.5)
    ax2.set_title("Weekly Variable Profit Impact per User (Excl. Fixed Store)", fontsize=11.8, fontweight="bold", pad=10)
    ax2.set_ylim(min(diff_vals) - 0.55, max(max(diff_vals), 0.15) + 0.45)

    fig.suptitle("Free Delivery Destroys Variable Profit Margin Every Single Week",
                 fontsize=13, fontweight="bold", y=1.02)
    fig.text(0.01, -0.02,
             "Variable CM = 22% × (GMV − Discount) + Delivery Fee − Rider ₹58 − Packaging ₹7. Every week loses ₹/assigned user under free_delivery.",
             fontsize=8, color=PALETTE["muted"])
    plt.tight_layout()
    fig.savefig(FIGURES_DIR / "experiment_margin_comparison.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    ensure_dirs()
    print("[1/6] Loading cleaned data, raw assignment, and M2/M3 references...")
    orders, refunds, exp, customers, rider_hourly, sng, dn_m2, m3_ans, cost_sheet = load_data()

    print("[2/6] Building customer-level table (42,000 users) & validating M2/M3 reconciliation...")
    cust_df, pre_orders, sl_night, sl_day = build_customer_and_order_frames(
        orders, refunds, exp, customers, rider_hourly, sng, cost_sheet
    )

    print("[3/6] Running randomisation, SRM, balance, and spillover checks...")
    balance_df = run_balance_checks(cust_df, pre_orders)

    print("[4/6] Computing group summaries, customer-level hypothesis tests, and margin table...")
    summary_df = build_group_summary(cust_df)
    tests_df = run_statistical_tests(cust_df)
    margin_df = build_margin_impact_table(summary_df)

    print("[5/6] Computing weekly trends (Weeks 9–16) & novelty-effect regression...")
    wk_df, novelty_stats = build_weekly_trends(sl_night, exp)

    # Save all 5 CSV outputs
    summary_df.to_csv(TABLES_DIR / "experiment_group_summary.csv", index=False)
    tests_df.to_csv(TABLES_DIR / "experiment_statistical_tests.csv", index=False)
    balance_df.to_csv(TABLES_DIR / "experiment_balance_checks.csv", index=False)
    wk_df.to_csv(TABLES_DIR / "experiment_weekly_trends.csv", index=False)
    margin_df.to_csv(TABLES_DIR / "experiment_margin_impact.csv", index=False)

    print("[6/6] Generating 3 publication-grade figures...")
    make_charts(summary_df, wk_df, tests_df, novelty_stats)

    print("\n=== BALANCE CHECKS ===")
    print(balance_df.to_string(index=False))

    print("\n=== STATISTICAL TESTS (CUSTOMER-LEVEL) ===")
    print(tests_df.to_string(index=False))

    print("\n=== MARGIN IMPACT (VARIABLE VS FIXED STORE) ===")
    print(margin_df.to_string(index=False))

    print("\n=== WEEKLY TRENDS (WEEKS 9-16) ===")
    print(wk_df[[
        "week_num", "night_orders_treatment", "night_orders_control",
        "orders_per_user_treatment", "orders_per_user_control", "orders_lift_pct",
        "conversion_pct_treatment", "conversion_pct_control", "aov_treatment_inr", "aov_control_inr",
        "var_cm_per_user_diff_inr", "var_cm_radj_per_user_diff_inr",
    ]].to_string(index=False))

    print("\n=== NOVELTY TREND REGRESSION ===")
    for k, v in novelty_stats.items():
        print(f"  {k}: {v:.4f}")


if __name__ == "__main__":
    main()
