from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


# =========================================================
# CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Zippto Night Owl | Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

BG = "#080F1E"
PANEL = "#101B30"
CARD = "#16243B"
BLUE = "#4169E1"
CYAN = "#22D3EE"
GREEN = "#22C55E"
RED = "#EF4444"
TEXT = "#F8FAFC"
MUTED = "#94A3B8"


# =========================================================
# STYLING
# =========================================================

st.markdown("""
<style>
    .stApp {
        background: #080F1E;
        color: #F8FAFC;
    }

    [data-testid="stSidebar"] {
        background: #101B30;
        border-right: 1px solid #263650;
    }

    [data-testid="stMetric"] {
        background: #16243B;
        border: 1px solid #263650;
        padding: 20px;
        border-radius: 12px;
    }

    [data-testid="stMetricLabel"] {
        color: #94A3B8;
    }

    [data-testid="stMetricValue"] {
        color: #F8FAFC;
    }

    h1, h2, h3 {
        color: #F8FAFC;
    }

    .hero {
        background: linear-gradient(115deg, #101B30, #172C50);
        border: 1px solid #29466E;
        border-radius: 16px;
        padding: 28px;
        margin-bottom: 24px;
    }

    .hero-title {
        font-size: 30px;
        font-weight: 800;
        color: #F8FAFC;
        letter-spacing: 1px;
    }

    .hero-sub {
        color: #94A3B8;
        font-size: 14px;
        margin-top: 8px;
    }

    .insight {
        background: #101B30;
        border-left: 4px solid #22D3EE;
        border-radius: 8px;
        padding: 16px;
        margin: 10px 0;
        color: #E2E8F0;
    }

    .negative {
        color: #EF4444;
        font-weight: 700;
    }

    .positive {
        color: #22C55E;
        font-weight: 700;
    }

    footer {
        visibility: hidden;
    }
</style>
""", unsafe_allow_html=True)


# =========================================================
# DATA LOADING
# =========================================================

@st.cache_data
def load_csv(filename):
    path = DATA_DIR / filename

    if not path.exists():
        return pd.DataFrame()

    return pd.read_csv(path)


FILES = {
    "day_night": "day_night_unit_economics.csv",
    "city": "city_unit_economics.csv",
    "night_city": "night_city_unit_economics.csv",
    "cost": "cost_breakdown.csv",
    "hourly": "hourly_unit_economics.csv",
    "experiment": "experiment_group_summary.csv",
    "tests": "experiment_statistical_tests.csv",
    "weekly": "experiment_weekly_trends.csv",
    "stores": "store_night_profitability.csv",
}

data = {
    key: load_csv(filename)
    for key, filename in FILES.items()
}

missing = [
    FILES[key]
    for key, df in data.items()
    if df.empty
]

if missing:
    st.error("Some dashboard data files are missing:")
    for filename in missing:
        st.write(f"- {filename}")
    st.stop()


# =========================================================
# HELPERS
# =========================================================

def money(value, decimals=2):
    return f"₹{value:,.{decimals}f}"


def number(value):
    return f"{value:,.0f}"


def metric_card(label, value, help_text=None):
    st.metric(label, value, help=help_text)


def chart_layout(fig, height=380):
    fig.update_layout(
        height=height,
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        font=dict(color=TEXT),
        margin=dict(l=20, r=20, t=45, b=20),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            font=dict(color=TEXT)
        ),
        xaxis=dict(
            gridcolor="#263650",
            zerolinecolor="#475569"
        ),
        yaxis=dict(
            gridcolor="#263650",
            zerolinecolor="#475569"
        )
    )
    return fig


def heading(title, subtitle):
    st.markdown(f"## {title}")
    st.caption(subtitle)


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:
    st.markdown("# 🌙 ZIPPTO")
    st.markdown("### NIGHT OWL")
    st.caption("PROFITABILITY INTELLIGENCE")
    st.divider()

    page = st.radio(
        "NAVIGATION",
        [
            "Executive Overview",
            "Night Unit Economics",
            "Experiment Analysis",
            "City & Store Insights"
        ]
    )

    st.divider()
    st.caption("DATA PERIOD")
    st.markdown("Aug – Nov 2026")
    st.caption("Indian Standard Time (IST)")

    st.divider()
    st.caption("Built with Python · SQL · Streamlit · Plotly")


# =========================================================
# HEADER
# =========================================================

st.markdown("""
<div class="hero">
    <div class="hero-title">ZIPPTO NIGHT OWL</div>
    <div class="hero-sub">
        LATE-NIGHT DELIVERY | PROFITABILITY INTELLIGENCE
        <br>
        Understanding unit economics, customer behaviour and
        promotional profitability.
    </div>
</div>
""", unsafe_allow_html=True)


# =========================================================
# EXECUTIVE OVERVIEW
# =========================================================

if page == "Executive Overview":

    heading(
        "Executive Overview",
        "A financial overview of day and late-night delivery operations."
    )

    df = data["day_night"]

    night = df[df["segment"] == "Night"].iloc[0]
    day = df[df["segment"] == "Day"].iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Night Orders",
        number(night["delivered_orders"])
    )

    c2.metric(
        "Night GMV",
        money(night["gmv_inr"], 0)
    )

    c3.metric(
        "Night CM / Order",
        money(night["cm_per_order_pre_refund_inr"])
    )

    c4.metric(
        "Night Refund Rate",
        f'{night["refund_rate_pct_of_gmv"]:.2f}%'
    )

    st.divider()

    left, right = st.columns(2)

    with left:
        st.subheader("Contribution Margin Comparison")

        chart_df = pd.DataFrame({
            "Segment": ["Day", "Night"],
            "Contribution Margin": [
                day["cm_pre_refund_inr"],
                night["cm_pre_refund_inr"]
            ]
        })

        fig = px.bar(
            chart_df,
            x="Segment",
            y="Contribution Margin",
            color="Segment",
            color_discrete_map={
                "Day": CYAN,
                "Night": RED
            },
            text_auto=".2s"
        )

        st.plotly_chart(
            chart_layout(fig),
            use_container_width=True
        )

    with right:
        st.subheader("Contribution Margin per Order")

        chart_df = pd.DataFrame({
            "Segment": ["Day", "Night"],
            "CM per Order": [
                day["cm_per_order_pre_refund_inr"],
                night["cm_per_order_pre_refund_inr"]
            ]
        })

        fig = px.bar(
            chart_df,
            x="Segment",
            y="CM per Order",
            color="Segment",
            color_discrete_map={
                "Day": CYAN,
                "Night": RED
            },
            text_auto=".2f"
        )

        st.plotly_chart(
            chart_layout(fig),
            use_container_width=True
        )

    st.divider()

    st.subheader("Executive Financial Comparison")

    comparison = df[[
        "segment",
        "delivered_orders",
        "gmv_inr",
        "net_revenue_inr",
        "total_costs_inr",
        "cm_pre_refund_inr",
        "cm_refund_margin_adj_inr",
        "cm_per_order_pre_refund_inr"
    ]].copy()

    comparison.columns = [
        "Segment",
        "Delivered Orders",
        "GMV (₹)",
        "Net Revenue (₹)",
        "Total Costs (₹)",
        "CM Before Refund Adjustment (₹)",
        "Refund-Adjusted CM (₹)",
        "CM per Order (₹)"
    ]

    st.dataframe(
        comparison,
        use_container_width=True,
        hide_index=True
    )

    st.markdown(
        '<div class="insight">'
        '<b>Key CFO Insight:</b> Night operations currently generate '
        'negative contribution margin, while day operations remain '
        'profitable. Night economics require cost and pricing intervention.'
        '</div>',
        unsafe_allow_html=True
    )


# =========================================================
# NIGHT UNIT ECONOMICS
# =========================================================

elif page == "Night Unit Economics":

    heading(
        "Night Unit Economics",
        "Understand the cost structure and hourly profitability "
        "of late-night operations (00:00–03:59 IST)."
    )

    night = data["day_night"].query(
        "segment == 'Night'"
    ).iloc[0]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Net Revenue / Order", money(night["net_revenue_per_order_inr"]))
    c2.metric("Rider Cost / Order", money(night["rider_cost_per_order_inr"]))
    c3.metric("Store Cost / Order", money(night["store_cost_per_order_inr"]))
    c4.metric("CM / Order", money(night["cm_per_order_pre_refund_inr"]))

    st.divider()

    left, right = st.columns(2)

    with left:
        st.subheader("Night Cost Breakdown")

        cost = data["cost"].query(
            "segment == 'Night'"
        )

        fig = px.pie(
            cost,
            names="cost_component",
            values="total_cost_inr",
            hole=0.58,
            color_discrete_sequence=[BLUE, CYAN, "#64748B", "#F59E0B"]
        )

        fig.update_traces(
            textposition="inside",
            textinfo="percent+label"
        )

        st.plotly_chart(
            chart_layout(fig),
            use_container_width=True
        )

    with right:
        st.subheader("Cost per Delivered Order")

        fig = px.bar(
            cost,
            x="cost_component",
            y="cost_per_order_inr",
            color="cost_component",
            text_auto=".2f",
            color_discrete_sequence=[BLUE, CYAN, "#64748B", "#F59E0B"]
        )

        st.plotly_chart(
            chart_layout(fig),
            use_container_width=True
        )

    st.divider()

    st.subheader("Hourly Night Profitability")

    hourly = data["hourly"].query(
        "hour_band == 'Night'"
    ).copy()

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=hourly["segment"],
        y=hourly["cm_per_order_pre_refund_inr"],
        name="Before Refund Adjustment",
        marker_color=BLUE
    ))

    fig.add_trace(go.Scatter(
        x=hourly["segment"],
        y=hourly["cm_per_order_refund_margin_adj_inr"],
        name="Refund Adjusted",
        mode="lines+markers",
        line=dict(color=CYAN, width=3)
    ))

    fig.add_hline(
        y=0,
        line_dash="dash",
        line_color=RED
    )

    fig.update_layout(
        barmode="group",
        yaxis_title="Contribution Margin per Order (₹)",
        xaxis_title="Hour (IST)"
    )

    st.plotly_chart(
        chart_layout(fig),
        use_container_width=True
    )

    st.subheader("Hourly Financial Details")

    st.dataframe(
        hourly[[
            "segment",
            "delivered_orders",
            "aov_inr",
            "net_revenue_per_order_inr",
            "total_costs_inr",
            "cm_per_order_pre_refund_inr",
            "cm_per_order_refund_margin_adj_inr"
        ]].rename(columns={
            "segment": "Hour",
            "delivered_orders": "Orders",
            "aov_inr": "AOV (₹)",
            "net_revenue_per_order_inr": "Revenue / Order (₹)",
            "total_costs_inr": "Total Costs (₹)",
            "cm_per_order_pre_refund_inr": "CM / Order (₹)",
            "cm_per_order_refund_margin_adj_inr": "Refund-Adjusted CM / Order (₹)"
        }),
        use_container_width=True,
        hide_index=True
    )


# =========================================================
# EXPERIMENT ANALYSIS
# =========================================================

elif page == "Experiment Analysis":

    heading(
        "Experiment Analysis",
        "Evaluate whether free delivery improves late-night "
        "customer activity and profitability."
    )

    exp = data["experiment"]

    control = exp[
        exp["experiment_group"] == "control"
    ].iloc[0]

    treatment = exp[
        exp["experiment_group"] == "free_delivery"
    ].iloc[0]

    lift = (
        treatment["night_orders_per_assigned_user"]
        / control["night_orders_per_assigned_user"] - 1
    ) * 100

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Control Users", number(control["assigned_users"]))
    c2.metric("Treatment Users", number(treatment["assigned_users"]))
    c3.metric("Night Orders Lift", f"+{lift:.2f}%")
    c4.metric(
        "Treatment CM / User",
        money(treatment["var_cm_pre_refund_per_user_inr"])
    )

    st.divider()

    st.subheader("Control vs Free Delivery")

    chart_df = pd.DataFrame({
        "Group": ["Control", "Free Delivery"],
        "Orders per Assigned User": [
            control["night_orders_per_assigned_user"],
            treatment["night_orders_per_assigned_user"]
        ],
        "Variable CM per Assigned User": [
            control["var_cm_pre_refund_per_user_inr"],
            treatment["var_cm_pre_refund_per_user_inr"]
        ]
    })

    left, right = st.columns(2)

    with left:
        fig = px.bar(
            chart_df,
            x="Group",
            y="Orders per Assigned User",
            color="Group",
            text_auto=".3f",
            color_discrete_sequence=[BLUE, CYAN]
        )
        st.plotly_chart(
            chart_layout(fig),
            use_container_width=True
        )

    with right:
        fig = px.bar(
            chart_df,
            x="Group",
            y="Variable CM per Assigned User",
            color="Group",
            text_auto=".2f",
            color_discrete_sequence=[BLUE, CYAN]
        )
        st.plotly_chart(
            chart_layout(fig),
            use_container_width=True
        )

    st.divider()

    st.subheader("Statistical Significance")

    tests = data["tests"].copy()

    st.dataframe(
        tests,
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "A result is statistically significant at the 5% level "
        "when p-value < 0.05."
    )

    st.divider()

    st.subheader("Weekly Experiment Trends")

    weekly = data["weekly"].sort_values("week_num")

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=weekly["week_num"],
        y=weekly["orders_per_user_treatment"],
        name="Free Delivery",
        mode="lines+markers",
        line=dict(color=CYAN, width=3)
    ))

    fig.add_trace(go.Scatter(
        x=weekly["week_num"],
        y=weekly["orders_per_user_control"],
        name="Control",
        mode="lines+markers",
        line=dict(color=BLUE, width=3)
    ))

    fig.update_layout(
        xaxis_title="Experiment Week",
        yaxis_title="Night Orders per Assigned User"
    )

    st.plotly_chart(
        chart_layout(fig),
        use_container_width=True
    )

    st.markdown(
        '<div class="insight">'
        '<b>Experiment Conclusion:</b> Free delivery increased '
        'night orders per assigned user by approximately 14.85%, '
        'but reduced variable contribution margin per assigned user. '
        'The volume lift did not compensate for the promotional cost.'
        '</div>',
        unsafe_allow_html=True
    )


# =========================================================
# CITY & STORE INSIGHTS
# =========================================================

elif page == "City & Store Insights":

    heading(
        "City & Store Insights",
        "Identify geographic profitability differences "
        "and store-level performance."
    )

    cities = data["night_city"].sort_values(
        "rank_best_to_worst"
    ).copy()

    best = cities.iloc[0]
    worst = cities.iloc[-1]

    c1, c2, c3 = st.columns(3)

    c1.metric("Cities Analysed", str(len(cities)))
    c2.metric("Best Night CM / Order", money(best["cm_per_order_pre_refund_inr"]))
    c3.metric("Worst Night CM / Order", money(worst["cm_per_order_pre_refund_inr"]))

    st.divider()

    st.subheader("Night Contribution Margin by City")

    fig = px.bar(
        cities,
        x="segment",
        y="cm_per_order_pre_refund_inr",
        color="cm_per_order_pre_refund_inr",
        color_continuous_scale=["#EF4444", "#4169E1", "#22D3EE"],
        text_auto=".2f"
    )

    fig.add_hline(
        y=0,
        line_dash="dash",
        line_color=TEXT
    )

    fig.update_layout(
        xaxis_title="City",
        yaxis_title="CM per Delivered Order (₹)"
    )

    st.plotly_chart(
        chart_layout(fig),
        use_container_width=True
    )

    st.subheader("Night City Financial Details")

    st.dataframe(
        cities[[
            "segment",
            "delivered_orders",
            "gmv_inr",
            "refund_rate_pct_of_gmv",
            "cm_pre_refund_inr",
            "cm_refund_margin_adj_inr",
            "cm_per_order_pre_refund_inr",
            "rank_best_to_worst"
        ]].rename(columns={
            "segment": "City",
            "delivered_orders": "Orders",
            "gmv_inr": "GMV (₹)",
            "refund_rate_pct_of_gmv": "Refund Rate (%)",
            "cm_pre_refund_inr": "CM (₹)",
            "cm_refund_margin_adj_inr": "Refund-Adjusted CM (₹)",
            "cm_per_order_pre_refund_inr": "CM / Order (₹)",
            "rank_best_to_worst": "Rank"
        }),
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    st.subheader("Store-Level Night Profitability")

    stores = data["stores"].sort_values(
        "cm_pre_refund_inr"
    )

    fig = px.bar(
        stores,
        x="store_id",
        y="cm_pre_refund_inr",
        color="cm_pre_refund_inr",
        color_continuous_scale=["#EF4444", "#4169E1", "#22C55E"],
        hover_data=["city", "delivered_orders", "avg_orders_per_night"]
    )

    fig.add_hline(
        y=0,
        line_dash="dash",
        line_color=TEXT
    )

    fig.update_layout(
        xaxis_title="Store",
        yaxis_title="Contribution Margin (₹)"
    )

    st.plotly_chart(
        chart_layout(fig),
        use_container_width=True
    )

    st.dataframe(
        stores[[
            "store_id",
            "city",
            "delivered_orders",
            "avg_orders_per_night",
            "cm_pre_refund_inr",
            "cm_refund_margin_adj_inr",
            "cm_per_order_pre_refund_inr"
        ]].rename(columns={
            "store_id": "Store ID",
            "city": "City",
            "delivered_orders": "Orders",
            "avg_orders_per_night": "Avg Orders / Night",
            "cm_pre_refund_inr": "CM (₹)",
            "cm_refund_margin_adj_inr": "Refund-Adjusted CM (₹)",
            "cm_per_order_pre_refund_inr": "CM / Order (₹)"
        }),
        use_container_width=True,
        hide_index=True
    )


# =========================================================
# FOOTER
# =========================================================

st.divider()

st.markdown(
    "<div style='text-align:center;color:#94A3B8;padding:12px;'>"
    "ZIPPTO NIGHT OWL · DATA ANALYTICS PROJECT · 2026"
    "<br>Python · SQL · Power BI · Streamlit · Plotly"
    "</div>",
    unsafe_allow_html=True
)
