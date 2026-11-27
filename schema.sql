-- Datasphere Sales Analytics - MySQL schema
-- Run with:  mysql -u root -p < schema.sql
CREATE DATABASE IF NOT EXISTS datasphere_analytics
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE datasphere_analytics;

CREATE TABLE IF NOT EXISTS users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    full_name     VARCHAR(120)  NOT NULL,
    email         VARCHAR(190)  NOT NULL UNIQUE,
    password_hash VARCHAR(255)  NOT NULL,
    created_at    TIMESTAMP     DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sales (
    order_id       VARCHAR(20)   PRIMARY KEY,
    order_date     DATE          NOT NULL,
    city           VARCHAR(60)   NOT NULL,
    state          VARCHAR(60)   NOT NULL,
    category       VARCHAR(40)   NOT NULL,
    product        VARCHAR(60)   NOT NULL,
    quantity_sold  INT           NOT NULL,
    unit_price_inr DECIMAL(12,2) NOT NULL,
    discount_percent DECIMAL(5,2) NOT NULL,
    revenue_inr    DECIMAL(14,2) NOT NULL,
    profit_inr     DECIMAL(14,2) NOT NULL,
    stock_level    INT           NOT NULL,
    INDEX idx_sales_date (order_date),
    INDEX idx_sales_city (city),
    INDEX idx_sales_category (category)
);

CREATE TABLE IF NOT EXISTS predictions (
    id                INT AUTO_INCREMENT PRIMARY KEY,
    user_id           INT           NOT NULL,
    city              VARCHAR(60)   NOT NULL,
    state             VARCHAR(60)   NOT NULL,
    category          VARCHAR(40)   NOT NULL,
    product           VARCHAR(60)   NOT NULL,
    quantity_sold     INT           NOT NULL,
    unit_price_inr    DECIMAL(12,2) NOT NULL,
    discount_percent  DECIMAL(5,2)  NOT NULL,
    predicted_revenue DECIMAL(14,2) NOT NULL,
    predicted_profit  DECIMAL(14,2) NOT NULL,
    created_at        TIMESTAMP     DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_pred_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
