-- =============================================================================
-- Zippto Night Owl — MySQL 8.4 Database Schema
-- Milestone: M3 (Business Questions Q1-Q12)
-- Source: Cleaned M1 datasets, M2 store-night grid, and read-only dimensions
-- =============================================================================

CREATE DATABASE IF NOT EXISTS zippto_night_owl
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE zippto_night_owl;

-- Disable FK checks only while dropping/recreating tables in clean order
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS refunds_cleaned;
DROP TABLE IF EXISTS orders_cleaned;
DROP TABLE IF EXISTS store_night_grid;
DROP TABLE IF EXISTS experiment_assignment;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS stores;
DROP TABLE IF EXISTS riders;
DROP TABLE IF EXISTS city_mapping;
DROP TABLE IF EXISTS cost_rider_by_hour;
DROP TABLE IF EXISTS cost_parameters;
DROP TABLE IF EXISTS data_quality_summary;

SET FOREIGN_KEY_CHECKS = 1;

-- -----------------------------------------------------------------------------
-- Dimension Tables
-- -----------------------------------------------------------------------------
CREATE TABLE customers (
  customer_id  VARCHAR(20)  NOT NULL,
  city         VARCHAR(30)  NOT NULL,
  signup_date  DATE         NOT NULL,
  PRIMARY KEY (customer_id),
  INDEX idx_customers_city (city)
) ENGINE=InnoDB;

CREATE TABLE stores (
  store_id       VARCHAR(20) NOT NULL,
  city           VARCHAR(30) NOT NULL,
  night_enabled  TINYINT(1)  NOT NULL,
  PRIMARY KEY (store_id),
  INDEX idx_stores_city (city),
  INDEX idx_stores_night_enabled (night_enabled)
) ENGINE=InnoDB;

CREATE TABLE riders (
  rider_id  VARCHAR(20) NOT NULL,
  city      VARCHAR(30) NOT NULL,
  PRIMARY KEY (rider_id),
  INDEX idx_riders_city (city)
) ENGINE=InnoDB;

CREATE TABLE experiment_assignment (
  customer_id       VARCHAR(20) NOT NULL,
  experiment_group  VARCHAR(30) NOT NULL,
  assigned_at       DATE        NOT NULL,
  PRIMARY KEY (customer_id),
  INDEX idx_exp_group (experiment_group),
  CONSTRAINT fk_exp_customer
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
) ENGINE=InnoDB;

CREATE TABLE city_mapping (
  raw_city                 VARCHAR(40) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
  raw_city_repr            VARCHAR(50) NOT NULL,
  canonical_city           VARCHAR(30) NOT NULL,
  was_corrected            TINYINT(1)  NOT NULL,
  raw_row_count            INT         NOT NULL,
  has_trailing_whitespace  TINYINT(1)  NOT NULL,
  store_city_mismatches    INT         NOT NULL,
  rider_city_mismatches    INT         NOT NULL,
  customer_city_mismatches INT         NOT NULL,
  PRIMARY KEY (raw_city)
) ENGINE=InnoDB;

CREATE TABLE cost_rider_by_hour (
  hour                  TINYINT       NOT NULL,
  rider_cost_per_order  DECIMAL(10,2) NOT NULL,
  PRIMARY KEY (hour)
) ENGINE=InnoDB;

CREATE TABLE cost_parameters (
  param_key    VARCHAR(60)   NOT NULL,
  param_value  DECIMAL(12,4) NOT NULL,
  notes        TEXT          NULL,
  PRIMARY KEY (param_key)
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- Fact Tables (M1 Cleaned Outputs)
-- -----------------------------------------------------------------------------
CREATE TABLE orders_cleaned (
  order_id          VARCHAR(20)   NOT NULL,
  customer_id       VARCHAR(20)   NOT NULL,
  store_id          VARCHAR(20)   NOT NULL,
  rider_id          VARCHAR(20)   NOT NULL,
  city              VARCHAR(30)   NOT NULL,
  city_raw          VARCHAR(40) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
  created_at_ist    DATETIME      NOT NULL,
  created_at_raw    VARCHAR(30)   NOT NULL,
  raw_timezone      VARCHAR(10)   NOT NULL,
  is_raw_utc        TINYINT(1)    NOT NULL,
  source_system     VARCHAR(20)   NOT NULL,
  order_date_ist    DATE          NOT NULL,
  hour_ist          TINYINT       NOT NULL,
  hour_band         VARCHAR(30)   NOT NULL,
  is_night_ist      TINYINT(1)    NOT NULL,
  is_since_launch   TINYINT(1)    NOT NULL,
  week_num          TINYINT       NOT NULL,
  status            VARCHAR(20)   NOT NULL,
  gmv               DECIMAL(12,2) NOT NULL,
  discount          DECIMAL(12,2) NOT NULL,
  delivery_fee      DECIMAL(10,2) NOT NULL,
  promo_code        VARCHAR(20)   NULL,
  promised_minutes  TINYINT       NOT NULL,
  delivered_minutes DECIMAL(6,2)  NOT NULL,
  is_test           TINYINT(1)    NOT NULL,
  PRIMARY KEY (order_id),
  INDEX idx_orders_customer (customer_id),
  INDEX idx_orders_store_date (store_id, order_date_ist),
  INDEX idx_orders_city (city),
  INDEX idx_orders_launch_night (is_since_launch, is_night_ist),
  INDEX idx_orders_hour (hour_ist),
  CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
  CONSTRAINT fk_orders_store    FOREIGN KEY (store_id)    REFERENCES stores(store_id),
  CONSTRAINT fk_orders_rider    FOREIGN KEY (rider_id)    REFERENCES riders(rider_id),
  CONSTRAINT fk_orders_hour     FOREIGN KEY (hour_ist)    REFERENCES cost_rider_by_hour(hour)
) ENGINE=InnoDB;

CREATE TABLE refunds_cleaned (
  refund_order_id                VARCHAR(25)   NOT NULL,
  order_id                       VARCHAR(20)   NOT NULL,
  customer_id                    VARCHAR(20)   NOT NULL,
  store_id                       VARCHAR(20)   NOT NULL,
  rider_id                       VARCHAR(20)   NOT NULL,
  city                           VARCHAR(30)   NOT NULL,
  city_raw                       VARCHAR(40) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
  created_at_ist                 DATETIME      NOT NULL,
  created_at_raw                 VARCHAR(30)   NOT NULL,
  raw_timezone                   VARCHAR(10)   NOT NULL,
  is_raw_utc                     TINYINT(1)    NOT NULL,
  source_system                  VARCHAR(20)   NOT NULL,
  order_date_ist                 DATE          NOT NULL,
  hour_ist                       TINYINT       NOT NULL,
  hour_band                      VARCHAR(30)   NOT NULL,
  is_night_ist                   TINYINT(1)    NOT NULL,
  is_since_launch                TINYINT(1)    NOT NULL,
  week_num                       TINYINT       NOT NULL,
  original_order_created_at_ist  DATETIME      NOT NULL,
  original_order_is_night_ist    TINYINT(1)    NOT NULL,
  original_order_is_since_launch TINYINT(1)    NOT NULL,
  status                         VARCHAR(20)   NOT NULL,
  gmv                            DECIMAL(12,2) NOT NULL,
  original_order_gmv             DECIMAL(12,2) NOT NULL,
  refund_type                    VARCHAR(10)   NOT NULL,
  discount                       DECIMAL(12,2) NOT NULL,
  delivery_fee                   DECIMAL(10,2) NOT NULL,
  promised_minutes               TINYINT       NOT NULL,
  is_test                        TINYINT(1)    NOT NULL,
  PRIMARY KEY (refund_order_id),
  UNIQUE KEY uq_refund_order_id (order_id),
  INDEX idx_refunds_orig_flags (original_order_is_since_launch, original_order_is_night_ist),
  CONSTRAINT fk_refunds_order FOREIGN KEY (order_id) REFERENCES orders_cleaned(order_id)
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- M2 Complete Store-Night Grid (16 night-enabled stores x 56 nights = 896 rows)
-- -----------------------------------------------------------------------------
CREATE TABLE store_night_grid (
  store_id                 VARCHAR(20)   NOT NULL,
  city                     VARCHAR(30)   NOT NULL,
  order_date_ist           DATE          NOT NULL,
  delivered_orders         INT           NOT NULL,
  gmv_inr                  DECIMAL(14,2) NOT NULL,
  discount_inr             DECIMAL(14,2) NOT NULL,
  delivery_fee_inr         DECIMAL(14,2) NOT NULL,
  net_revenue_inr          DECIMAL(14,2) NOT NULL,
  rider_cost_inr           DECIMAL(14,2) NOT NULL,
  packaging_cost_inr       DECIMAL(14,2) NOT NULL,
  refund_count             INT           NOT NULL,
  refund_gmv_abs_inr       DECIMAL(14,2) NOT NULL,
  refund_margin_adj_inr    DECIMAL(14,2) NOT NULL,
  is_zero_order_night      TINYINT(1)    NOT NULL,
  fixed_store_cost_inr     DECIMAL(12,2) NOT NULL,
  store_cost_per_order_inr DECIMAL(12,4) NULL,
  cm_pre_refund_inr        DECIMAL(14,2) NOT NULL,
  cm_refund_margin_adj_inr DECIMAL(14,2) NOT NULL,
  cm_refund_full_loss_inr  DECIMAL(14,2) NOT NULL,
  PRIMARY KEY (store_id, order_date_ist),
  INDEX idx_sng_city (city),
  CONSTRAINT fk_sng_store FOREIGN KEY (store_id) REFERENCES stores(store_id)
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- M1 Audit Summary Table (used by Q10 & Q11 SQL queries)
-- -----------------------------------------------------------------------------
CREATE TABLE data_quality_summary (
  id              INT AUTO_INCREMENT NOT NULL,
  category        VARCHAR(50)  NOT NULL,
  metric          VARCHAR(120) NOT NULL,
  count_or_value  VARCHAR(60)  NOT NULL,
  remaining_rows  VARCHAR(30)  NULL,
  notes           TEXT         NULL,
  PRIMARY KEY (id),
  INDEX idx_dqs_category (category)
) ENGINE=InnoDB;
