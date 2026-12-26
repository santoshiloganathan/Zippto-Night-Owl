-- =============================================================================
-- Zippto Night Owl — Official 12 Business Questions (MySQL 8.4)
-- Definitions (from data/raw/questions.md):
--   - Night        = 00:00 to 03:59 IST (is_night_ist = 1)
--   - Day          = 04:00 to 23:59 IST (is_night_ist = 0)
--   - Since launch = created_at_ist >= '2026-09-28 00:00:00' (is_since_launch = 1)
--   - Cleaned data = DELIVERED, non-test, deduplicated orders in IST;
--                    refunds linked 1:1 via original base order_id.
-- =============================================================================

USE zippto_night_owl;

-- [Q1] How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
  COUNT(*) AS delivered_orders_all_16_weeks,
  MIN(order_date_ist) AS min_order_date_ist,
  MAX(order_date_ist) AS max_order_date_ist,
  COUNT(DISTINCT order_id) AS distinct_order_ids
FROM orders_cleaned
WHERE status = 'DELIVERED'
  AND is_test = 0;

-- [Q2] What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
WITH order_refunds AS (
  SELECT
    o.city,
    o.order_id,
    o.gmv,
    COALESCE(ABS(r.gmv), 0) AS refund_gmv_abs
  FROM orders_cleaned o
  LEFT JOIN refunds_cleaned r
    ON o.order_id = r.order_id
  WHERE o.is_since_launch = 1
)
SELECT
  RANK() OVER (ORDER BY SUM(gmv - refund_gmv_abs) DESC) AS city_rank,
  city,
  COUNT(*) AS delivered_orders,
  ROUND(SUM(gmv), 2) AS gross_gmv_inr,
  ROUND(SUM(refund_gmv_abs), 2) AS refund_gmv_abs_inr,
  ROUND(SUM(gmv - refund_gmv_abs), 2) AS net_gmv_inr
FROM order_refunds
GROUP BY city
ORDER BY city_rank;

-- [Q3] What share of orders since launch are night orders (%)?
SELECT
  SUM(CASE WHEN is_night_ist = 1 THEN 1 ELSE 0 END) AS night_orders,
  SUM(CASE WHEN is_night_ist = 0 THEN 1 ELSE 0 END) AS day_orders,
  COUNT(*) AS total_orders_since_launch,
  ROUND(100.0 * SUM(CASE WHEN is_night_ist = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_order_share_pct
FROM orders_cleaned
WHERE is_since_launch = 1;

-- [Q4] What is the average order value (GMV) of night orders and of day orders since launch?
SELECT
  CASE WHEN is_night_ist = 1 THEN 'Night' ELSE 'Day' END AS period,
  COUNT(*) AS delivered_orders,
  ROUND(SUM(gmv), 2) AS total_gmv_inr,
  ROUND(SUM(gmv) / COUNT(*), 2) AS aov_inr
FROM orders_cleaned
WHERE is_since_launch = 1
GROUP BY is_night_ist
ORDER BY is_night_ist DESC;

-- [Q5] What is the on-time % (delivered_minutes <= promised_minutes) for night and day orders since launch?
SELECT
  CASE WHEN is_night_ist = 1 THEN 'Night' ELSE 'Day' END AS period,
  SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
  COUNT(*) AS total_delivered_orders,
  ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct,
  ROUND(AVG(promised_minutes), 2) AS avg_promised_minutes,
  ROUND(AVG(delivered_minutes), 2) AS avg_delivered_minutes
FROM orders_cleaned
WHERE is_since_launch = 1
GROUP BY is_night_ist
ORDER BY is_night_ist DESC;

-- [Q6] Contribution margin per order for night and day since launch
-- (Official M2 formula: net revenue - rider - packaging - full night store fixed cost incl. zero-order nights)
WITH params AS (
  SELECT
    MAX(CASE WHEN param_key = 'gross_margin_on_goods' THEN param_value END) AS gm_pct,
    MAX(CASE WHEN param_key = 'packaging_cost_per_order' THEN param_value END) AS pkg_cost
  FROM cost_parameters
),
order_econ AS (
  SELECT
    CASE WHEN o.is_night_ist = 1 THEN 'Night' ELSE 'Day' END AS period,
    o.is_night_ist,
    o.order_id,
    (p.gm_pct * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue,
    c.rider_cost_per_order AS rider_cost,
    p.pkg_cost AS packaging_cost,
    COALESCE(p.gm_pct * ABS(r.gmv), 0) AS refund_margin_adj
  FROM orders_cleaned o
  CROSS JOIN params p
  JOIN cost_rider_by_hour c
    ON o.hour_ist = c.hour
  LEFT JOIN refunds_cleaned r
    ON o.order_id = r.order_id
  WHERE o.is_since_launch = 1
),
store_fixed AS (
  SELECT
    SUM(fixed_store_cost_inr) AS total_night_store_cost_inr,
    COUNT(*) AS eligible_store_nights,
    SUM(is_zero_order_night) AS zero_order_store_nights
  FROM store_night_grid
)
SELECT
  e.period,
  COUNT(*) AS delivered_orders,
  ROUND(SUM(e.net_revenue), 2) AS net_revenue_inr,
  ROUND(SUM(e.rider_cost), 2) AS rider_cost_inr,
  ROUND(SUM(e.packaging_cost), 2) AS packaging_cost_inr,
  ROUND(CASE WHEN e.is_night_ist = 1 THEN sf.total_night_store_cost_inr ELSE 0 END, 2) AS total_night_store_cost_inr,
  ROUND(SUM(e.net_revenue - e.rider_cost - e.packaging_cost)
        - CASE WHEN e.is_night_ist = 1 THEN sf.total_night_store_cost_inr ELSE 0 END, 2) AS total_cm_pre_refund_inr,
  ROUND((SUM(e.net_revenue - e.rider_cost - e.packaging_cost)
        - CASE WHEN e.is_night_ist = 1 THEN sf.total_night_store_cost_inr ELSE 0 END) / COUNT(*), 2) AS cm_per_order_pre_refund_inr,
  ROUND((SUM(e.net_revenue - e.rider_cost - e.packaging_cost - e.refund_margin_adj)
        - CASE WHEN e.is_night_ist = 1 THEN sf.total_night_store_cost_inr ELSE 0 END) / COUNT(*), 2) AS cm_per_order_refund_margin_adj_inr
FROM order_econ e
CROSS JOIN store_fixed sf
GROUP BY e.period, e.is_night_ist, sf.total_night_store_cost_inr
ORDER BY e.is_night_ist DESC;

-- [Q7] Which city has the most negative contribution margin per night order?
SELECT
  RANK() OVER (ORDER BY SUM(cm_pre_refund_inr) / SUM(delivered_orders) ASC) AS worst_to_best_rank,
  city,
  COUNT(*) AS store_nights,
  SUM(is_zero_order_night) AS zero_order_nights,
  SUM(delivered_orders) AS night_delivered_orders,
  ROUND(SUM(fixed_store_cost_inr), 2) AS fixed_store_cost_inr,
  ROUND(SUM(fixed_store_cost_inr) / SUM(delivered_orders), 2) AS store_cost_per_order_inr,
  ROUND(SUM(cm_pre_refund_inr), 2) AS total_night_cm_pre_refund_inr,
  ROUND(SUM(cm_pre_refund_inr) / SUM(delivered_orders), 2) AS night_cm_per_order_pre_refund_inr,
  ROUND(SUM(cm_refund_margin_adj_inr) / SUM(delivered_orders), 2) AS night_cm_per_order_refund_margin_adj_inr
FROM store_night_grid
GROUP BY city
ORDER BY worst_to_best_rank;

-- [Q8] Night repeat rate: % of customers with >=1 night order since launch who placed 2+ night orders
WITH customer_night_orders AS (
  SELECT
    customer_id,
    COUNT(*) AS night_order_count
  FROM orders_cleaned
  WHERE is_since_launch = 1
    AND is_night_ist = 1
  GROUP BY customer_id
)
SELECT
  COUNT(*) AS customers_with_1plus_night_orders,
  SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS customers_with_2plus_night_orders,
  ROUND(100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct,
  ROUND(AVG(night_order_count), 2) AS avg_night_orders_per_night_customer
FROM customer_night_orders;

-- [Q9] Refund rate (refunded GMV as % of delivered GMV) for night and day since launch
SELECT
  CASE WHEN o.is_night_ist = 1 THEN 'Night' ELSE 'Day' END AS period,
  COUNT(*) AS delivered_orders,
  SUM(CASE WHEN r.order_id IS NOT NULL THEN 1 ELSE 0 END) AS refund_count,
  ROUND(SUM(o.gmv), 2) AS delivered_gmv_inr,
  ROUND(SUM(COALESCE(ABS(r.gmv), 0)), 2) AS refunded_gmv_abs_inr,
  ROUND(100.0 * SUM(COALESCE(ABS(r.gmv), 0)) / SUM(o.gmv), 2) AS refund_rate_pct
FROM orders_cleaned o
LEFT JOIN refunds_cleaned r
  ON o.order_id = r.order_id
WHERE o.is_since_launch = 1
GROUP BY o.is_night_ist
ORDER BY o.is_night_ist DESC;

-- [Q10] How many duplicate order rows did you remove? (Sourced from verified M1 audit table)
SELECT
  category,
  metric,
  count_or_value,
  remaining_rows,
  notes
FROM data_quality_summary
WHERE category = 'Duplicate Audit'
   OR metric LIKE '2. Duplicate order_id rows removed%'
ORDER BY id;

-- [Q11] How many raw rows have timestamps stamped in UTC? (Sourced from verified M1 audit table)
SELECT
  category,
  metric,
  count_or_value,
  notes
FROM data_quality_summary
WHERE category = 'Timestamp Audit'
  AND metric LIKE 'Raw %timestamp rows%'
ORDER BY id;

-- [Q12] Experiment: night orders per assigned user (free_delivery vs control) since launch & % lift
WITH user_night_orders AS (
  SELECT
    customer_id,
    COUNT(*) AS night_orders
  FROM orders_cleaned
  WHERE is_since_launch = 1
    AND is_night_ist = 1
  GROUP BY customer_id
),
group_stats AS (
  SELECT
    ea.experiment_group,
    COUNT(*) AS assigned_users,
    SUM(COALESCE(uno.night_orders, 0)) AS night_orders,
    SUM(CASE WHEN COALESCE(uno.night_orders, 0) > 0 THEN 1 ELSE 0 END) AS night_active_users,
    SUM(COALESCE(uno.night_orders, 0)) / COUNT(*) AS night_orders_per_assigned_user
  FROM experiment_assignment ea
  LEFT JOIN user_night_orders uno
    ON ea.customer_id = uno.customer_id
  GROUP BY ea.experiment_group
)
SELECT
  gs.experiment_group,
  gs.assigned_users,
  gs.night_orders,
  gs.night_active_users,
  ROUND(gs.night_orders_per_assigned_user, 6) AS night_orders_per_assigned_user,
  ROUND(
    ((gs.night_orders_per_assigned_user /
      MAX(CASE WHEN gs.experiment_group = 'control' THEN gs.night_orders_per_assigned_user END) OVER ()) - 1) * 100.0,
    2
  ) AS pct_lift_vs_control
FROM group_stats gs
ORDER BY gs.experiment_group;
