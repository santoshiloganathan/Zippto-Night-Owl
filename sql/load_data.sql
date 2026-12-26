-- =============================================================================
-- Zippto Night Owl — Reproducible Data Load Script (MySQL 8.4)
-- NOTE: src/m3_mysql_runner.py performs the exact same load using batched
--       parameterized INSERTs via PyMySQL so local_infile does NOT need to be
--       enabled globally on the MySQL server.
--
-- If you prefer running LOAD DATA LOCAL INFILE manually, update the paths
-- below to your local repository path and start mysql with --local-infile=1.
-- =============================================================================

USE zippto_night_owl;

-- Replace <PROJECT_ROOT> with e.g. C:/Users/santo/OneDrive/Desktop/Zippto-Night-Owl

LOAD DATA LOCAL INFILE '<PROJECT_ROOT>/data/raw/customers.csv'
INTO TABLE customers
FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n' IGNORE 1 LINES
(customer_id, city, signup_date);

LOAD DATA LOCAL INFILE '<PROJECT_ROOT>/data/raw/stores.csv'
INTO TABLE stores
FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n' IGNORE 1 LINES
(store_id, city, @night_enabled)
SET night_enabled = IF(LOWER(TRIM(@night_enabled)) = 'true', 1, 0);

LOAD DATA LOCAL INFILE '<PROJECT_ROOT>/data/raw/riders.csv'
INTO TABLE riders
FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n' IGNORE 1 LINES
(rider_id, city);

LOAD DATA LOCAL INFILE '<PROJECT_ROOT>/data/raw/experiment_assignment.csv'
INTO TABLE experiment_assignment
FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n' IGNORE 1 LINES
(customer_id, experiment_group, assigned_at);

LOAD DATA LOCAL INFILE '<PROJECT_ROOT>/data/cleaned/city_mapping.csv'
INTO TABLE city_mapping
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
(raw_city, raw_city_repr, canonical_city, @was_corr, raw_row_count, @has_ws,
 store_city_mismatches, rider_city_mismatches, customer_city_mismatches)
SET was_corrected           = IF(LOWER(TRIM(@was_corr)) = 'true', 1, 0),
    has_trailing_whitespace = IF(LOWER(TRIM(@has_ws)) = 'true', 1, 0);

LOAD DATA LOCAL INFILE '<PROJECT_ROOT>/data/raw/cost_rider_by_hour.csv'
INTO TABLE cost_rider_by_hour
FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n' IGNORE 1 LINES
(hour, rider_cost_per_order);

LOAD DATA LOCAL INFILE '<PROJECT_ROOT>/data/cleaned/orders_cleaned.csv'
INTO TABLE orders_cleaned
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
(order_id, customer_id, store_id, rider_id, city, city_raw,
 created_at_ist, created_at_raw, raw_timezone, @is_utc, source_system,
 order_date_ist, hour_ist, hour_band, @is_night, @is_launch, week_num,
 status, gmv, discount, delivery_fee, @promo, promised_minutes, delivered_minutes, @is_test)
SET is_raw_utc      = IF(LOWER(TRIM(@is_utc)) = 'true', 1, 0),
    is_night_ist    = IF(LOWER(TRIM(@is_night)) = 'true', 1, 0),
    is_since_launch = IF(LOWER(TRIM(@is_launch)) = 'true', 1, 0),
    promo_code      = NULLIF(TRIM(@promo), ''),
    is_test         = IF(LOWER(TRIM(@is_test)) = 'true', 1, 0);

LOAD DATA LOCAL INFILE '<PROJECT_ROOT>/data/cleaned/refunds_cleaned.csv'
INTO TABLE refunds_cleaned
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
(refund_order_id, order_id, customer_id, store_id, rider_id, city, city_raw,
 created_at_ist, created_at_raw, raw_timezone, @is_utc, source_system,
 order_date_ist, hour_ist, hour_band, @is_night, @is_launch, week_num,
 original_order_created_at_ist, @orig_night, @orig_launch,
 status, gmv, original_order_gmv, refund_type, discount, delivery_fee, promised_minutes, @is_test)
SET is_raw_utc                     = IF(LOWER(TRIM(@is_utc)) = 'true', 1, 0),
    is_night_ist                   = IF(LOWER(TRIM(@is_night)) = 'true', 1, 0),
    is_since_launch                = IF(LOWER(TRIM(@is_launch)) = 'true', 1, 0),
    original_order_is_night_ist    = IF(LOWER(TRIM(@orig_night)) = 'true', 1, 0),
    original_order_is_since_launch = IF(LOWER(TRIM(@orig_launch)) = 'true', 1, 0),
    is_test                        = IF(LOWER(TRIM(@is_test)) = 'true', 1, 0);

LOAD DATA LOCAL INFILE '<PROJECT_ROOT>/outputs/tables/store_night_grid.csv'
INTO TABLE store_night_grid
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
(store_id, city, order_date_ist, delivered_orders, gmv_inr, discount_inr,
 delivery_fee_inr, net_revenue_inr, rider_cost_inr, packaging_cost_inr,
 refund_count, refund_gmv_abs_inr, refund_margin_adj_inr, @is_zero,
 fixed_store_cost_inr, @scpo, cm_pre_refund_inr, cm_refund_margin_adj_inr, cm_refund_full_loss_inr)
SET is_zero_order_night      = IF(LOWER(TRIM(@is_zero)) = 'true', 1, 0),
    store_cost_per_order_inr = NULLIF(TRIM(@scpo), '');

LOAD DATA LOCAL INFILE '<PROJECT_ROOT>/outputs/tables/data_quality_summary.csv'
INTO TABLE data_quality_summary
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
(category, metric, count_or_value, remaining_rows, notes);

-- Cost parameters from data/raw/cost_sheet.json
INSERT INTO cost_parameters (param_key, param_value, notes) VALUES
  ('gross_margin_on_goods', 0.2200, 'From cost_sheet.json'),
  ('packaging_cost_per_order', 7.0000, 'From cost_sheet.json (INR)'),
  ('night_store_cost_per_store_per_night_inr', 2300.0000, 'From cost_sheet.json (INR)');
