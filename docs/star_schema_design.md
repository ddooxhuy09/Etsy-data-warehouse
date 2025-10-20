# ETSY DATA WAREHOUSE - STAR SCHEMA DESIGN
## Master Data Management & Dimensional Modeling

### TỔNG QUAN KIẾN TRÚC
```
┌─────────────────────────────────────────────────────────────┐
│                    ETSY DATA WAREHOUSE                      │
│                     STAR SCHEMA                             │
└─────────────────────────────────────────────────────────────┘

┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│   FACT_SALES     │    │ FACT_FINANCIAL   │    │  FACT_DEPOSITS   │
│   (Primary)      │    │   TRANSACTIONS   │    │                  │
└──────────────────┘    └──────────────────┘    └──────────────────┘

        │                        │                        │
        └────────────────────────┼────────────────────────┘
                                 │
    ┌─────────────────────────────────────────────────────────┐
    │                DIMENSION TABLES                          │
    ├─────────────────┬─────────────────┬─────────────────────┤
    │   DIM_PRODUCT   │ DIM_CUSTOMER    │   DIM_TIME          │
    │   DIM_ORDER     │ DIM_GEOGRAPHY   │   DIM_PAYMENT       │
    │   DIM_CURRENCY  │ DIM_CHANNEL     │   DIM_STATUS        │
    └─────────────────┴─────────────────┴─────────────────────┘
```

---

## DIMENSION TABLES (Master Data)

### 1. DIM_PRODUCT (Product Master)
**Purpose**: Central product catalog với đầy đủ thông tin sản phẩm
**Source**: `listing` dataset

```sql
CREATE TABLE dim_product (
    product_key BIGINT PRIMARY KEY,           -- Surrogate key
    listing_id BIGINT NOT NULL,               -- Business key từ Etsy
    title STRING,
    description_clean STRING,
    price DECIMAL(15,2),
    currency_code STRING,
    quantity INTEGER,
    
    -- Product Classification
    category STRING,                          -- Từ tags analysis
    subcategory STRING,
    product_type STRING,
    
    -- Product Attributes  
    materials_list ARRAY<STRING>,
    tags_list ARRAY<STRING>,
    color STRING,
    material STRING,
    dimensions STRING,
    how_made STRING,                          -- Handmade, etc.
    
    -- Variations
    variation_1_type STRING,
    variation_1_name STRING, 
    variation_1_values STRING,
    variation_2_type STRING,
    variation_2_name STRING,
    variation_2_values STRING,
    
    -- Images
    image_urls ARRAY<STRING>,                 -- All image URLs
    primary_image_url STRING,
    
    -- Business Info
    sku_list ARRAY<STRING>,
    story STRING,
    instructions STRING,
    how_use STRING,
    fit_for STRING,
    country_origin STRING,
    
    -- SCD Type 2 fields
    effective_date TIMESTAMP,
    expiry_date TIMESTAMP,
    is_current BOOLEAN,
    created_date TIMESTAMP,
    updated_date TIMESTAMP
);
```

### 2. DIM_CUSTOMER (Customer Master)  
**Purpose**: Unified customer view với data governance
**Source**: `sold_orders`, `sold_order_items` datasets

```sql
CREATE TABLE dim_customer (
    customer_key BIGINT PRIMARY KEY,          -- Surrogate key
    buyer_user_id STRING NOT NULL,           -- Business key từ Etsy
    
    -- Personal Info (PII - cần encryption)
    full_name STRING,
    first_name STRING, 
    last_name STRING,
    buyer_username STRING,
    
    -- Customer Segmentation
    customer_segment STRING,                  -- VIP, Regular, New, etc.
    customer_lifetime_value DECIMAL(15,2),
    total_orders INTEGER,
    first_order_date TIMESTAMP,
    last_order_date TIMESTAMP,
    
    -- Geographic Info (Default shipping)
    default_country STRING,
    default_state STRING,
    default_city STRING,
    
    -- Behavioral Attributes
    preferred_payment_method STRING,
    avg_order_value DECIMAL(15,2),
    purchase_frequency STRING,               -- Monthly, Quarterly, etc.
    
    -- Data Quality
    data_quality_score DECIMAL(3,2),        -- 0.00 to 1.00
    
    -- SCD Type 2
    effective_date TIMESTAMP,
    expiry_date TIMESTAMP, 
    is_current BOOLEAN,
    created_date TIMESTAMP,
    updated_date TIMESTAMP
);
```

### 3. DIM_ORDER (Order Context)
**Purpose**: Order-level attributes và context
**Source**: `sold_orders` dataset

```sql
CREATE TABLE dim_order (
    order_key BIGINT PRIMARY KEY,            -- Surrogate key
    order_id BIGINT NOT NULL,                -- Business key từ Etsy
    
    -- Order Characteristics
    order_type STRING,                       -- Regular, In-person, etc.
    payment_method STRING,
    payment_type STRING, 
    number_of_items INTEGER,
    
    -- Discounts & Promotions
    coupon_code STRING,
    coupon_details STRING,
    has_discount BOOLEAN,
    discount_type STRING,                    -- Percentage, Fixed, etc.
    
    -- Shipping Info
    shipping_method STRING,
    shipping_country STRING,
    shipping_state STRING,
    shipping_city STRING,
    is_international BOOLEAN,
    
    -- Order Status Journey
    current_status STRING,
    order_channel STRING,                    -- Online, In-person
    
    -- Special Attributes
    is_gift BOOLEAN,
    has_personalization BOOLEAN,
    in_person_location STRING,
    
    -- Timestamps
    created_date TIMESTAMP,
    updated_date TIMESTAMP
);
```

### 4. DIM_TIME (Time Intelligence)
**Purpose**: Comprehensive time dimensions cho analytics
**Source**: Generated

```sql
CREATE TABLE dim_time (
    time_key INTEGER PRIMARY KEY,            -- YYYYMMDD format
    full_date DATE,
    
    -- Date Parts
    year INTEGER,
    quarter INTEGER,
    month INTEGER,
    week_of_year INTEGER,
    day_of_month INTEGER,
    day_of_week INTEGER,
    day_of_year INTEGER,
    
    -- Formatted Strings
    month_name STRING,
    day_name STRING,
    quarter_name STRING,
    
    -- Business Calendar
    is_weekend BOOLEAN,
    is_holiday BOOLEAN,
    holiday_name STRING,
    is_business_day BOOLEAN,
    
    -- Etsy Business Calendar
    etsy_season STRING,                      -- Holiday, Back-to-school, etc.
    is_peak_season BOOLEAN,
    selling_season STRING,
    
    -- Relative Dates
    is_current_day BOOLEAN,
    is_current_week BOOLEAN,
    is_current_month BOOLEAN,
    is_current_quarter BOOLEAN,
    is_current_year BOOLEAN
);
```

### 5. DIM_GEOGRAPHY (Location Master)
**Purpose**: Hierarchical geographic data
**Source**: Shipping addresses từ orders

```sql
CREATE TABLE dim_geography (
    geography_key BIGINT PRIMARY KEY,        -- Surrogate key
    
    -- Address Components
    country_code STRING,
    country_name STRING,
    state_code STRING,
    state_name STRING,
    city_name STRING,
    postal_code STRING,
    
    -- Geographic Hierarchy
    continent STRING,
    region STRING,                           -- North America, Europe, etc.
    sub_region STRING,
    
    -- Business Geography
    etsy_market STRING,                      -- Primary selling market
    shipping_zone STRING,                    -- Domestic, International
    tax_jurisdiction STRING,
    
    -- Coordinates (for mapping)
    latitude DECIMAL(10,8),
    longitude DECIMAL(11,8),
    
    -- Economics
    currency_code STRING,
    timezone STRING,
    
    created_date TIMESTAMP,
    updated_date TIMESTAMP
);
```

### 6. DIM_PAYMENT (Payment Methods)
**Purpose**: Payment and financial instrument master
**Source**: `direct_checkout`, `sold_orders`

```sql
CREATE TABLE dim_payment (
    payment_key BIGINT PRIMARY KEY,          -- Surrogate key
    
    -- Payment Method
    payment_method STRING,                   -- Credit Card, PayPal, etc.
    payment_type STRING,                     -- Online, In-person
    payment_provider STRING,                 -- Etsy Payments, PayPal, etc.
    
    -- Payment Characteristics  
    is_digital_wallet BOOLEAN,
    requires_verification BOOLEAN,
    processing_time_hours INTEGER,
    
    -- Risk & Security
    risk_level STRING,                       -- Low, Medium, High
    fraud_protection BOOLEAN,
    chargeback_protection BOOLEAN,
    
    -- Fees Structure
    has_processing_fee BOOLEAN,
    fee_structure_type STRING,               -- Percentage, Fixed, Hybrid
    
    created_date TIMESTAMP,
    updated_date TIMESTAMP
);
```

### 7. DIM_CURRENCY (Currency Master)
**Purpose**: Multi-currency support với exchange rates
**Source**: Various datasets

```sql
CREATE TABLE dim_currency (
    currency_key INTEGER PRIMARY KEY,        -- Surrogate key
    currency_code STRING NOT NULL,          -- USD, EUR, etc.
    
    -- Currency Info
    currency_name STRING,
    currency_symbol STRING,
    decimal_places INTEGER,
    
    -- Regional Info
    primary_country STRING,
    region STRING,
    
    -- Business Rules
    is_etsy_supported BOOLEAN,
    is_active BOOLEAN,
    
    created_date TIMESTAMP,
    updated_date TIMESTAMP
);

-- Separate table for exchange rates (SCD Type 2)
CREATE TABLE currency_exchange_rates (
    exchange_rate_key BIGINT PRIMARY KEY,
    from_currency_code STRING,
    to_currency_code STRING,
    rate DECIMAL(15,8),
    rate_date DATE,
    rate_source STRING,
    effective_timestamp TIMESTAMP,
    expiry_timestamp TIMESTAMP,
    is_current BOOLEAN
);
```

---

## FACT TABLES (Transaction Data)

### 1. FACT_SALES (Primary Fact Table)
**Purpose**: Core sales transactions với detailed metrics
**Source**: `sold_order_items` dataset
**Grain**: One row per order line item

```sql
CREATE TABLE fact_sales (
    sales_key BIGINT PRIMARY KEY,            -- Surrogate key
    
    -- Dimension Keys
    product_key BIGINT,                      -- FK to dim_product
    customer_key BIGINT,                     -- FK to dim_customer  
    order_key BIGINT,                        -- FK to dim_order
    sale_date_key INTEGER,                   -- FK to dim_time
    ship_date_key INTEGER,                   -- FK to dim_time
    paid_date_key INTEGER,                   -- FK to dim_time
    geography_key BIGINT,                    -- FK to dim_geography
    payment_key BIGINT,                      -- FK to dim_payment
    currency_key INTEGER,                    -- FK to dim_currency
    
    -- Business Keys (Degenerate Dimensions)
    transaction_id BIGINT,
    listing_id BIGINT,
    order_id BIGINT,
    sku STRING,
    
    -- Quantity Measures
    quantity_sold INTEGER,
    
    -- Revenue Measures (in listing currency)
    item_price DECIMAL(15,2),
    item_total DECIMAL(15,2),               -- quantity * price
    discount_amount DECIMAL(15,2),
    shipping_amount DECIMAL(15,2),
    shipping_discount DECIMAL(15,2),
    sales_tax DECIMAL(15,2),
    net_sales DECIMAL(15,2),               -- After discounts, before fees
    
    -- Cost Measures  
    processing_fees DECIMAL(15,2),
    etsy_fees DECIMAL(15,2),
    total_fees DECIMAL(15,2),
    
    -- Profit Measures
    gross_profit DECIMAL(15,2),            -- net_sales - total_fees
    profit_margin DECIMAL(5,4),            -- gross_profit / net_sales
    
    -- USD Converted Measures (for consolidation)
    item_total_usd DECIMAL(15,2),
    net_sales_usd DECIMAL(15,2), 
    gross_profit_usd DECIMAL(15,2),
    exchange_rate DECIMAL(15,8),
    conversion_date DATE,
    
    -- Product Variations (Semi-structured)
    variations STRING,                       -- JSON hoặc key-value pairs
    size STRING,
    style STRING, 
    color STRING,
    material STRING,
    personalization STRING,
    
    -- Flags
    is_refunded BOOLEAN,
    is_exchanged BOOLEAN,
    is_gift BOOLEAN,
    has_personalization BOOLEAN,
    
    -- Audit Fields
    created_timestamp TIMESTAMP,
    updated_timestamp TIMESTAMP,
    data_source STRING                       -- sold_order_items
);
```

### 2. FACT_FINANCIAL_TRANSACTIONS 
**Purpose**: All financial movements và accounting
**Source**: `statement` dataset
**Grain**: One row per financial transaction

```sql
CREATE TABLE fact_financial_transactions (
    financial_transaction_key BIGINT PRIMARY KEY, -- Surrogate key
    
    -- Dimension Keys
    transaction_date_key INTEGER,            -- FK to dim_time
    customer_key BIGINT,                     -- FK to dim_customer (nullable)
    order_key BIGINT,                        -- FK to dim_order (nullable)
    product_key BIGINT,                      -- FK to dim_product (nullable)
    currency_key INTEGER,                    -- FK to dim_currency
    
    -- Business Keys
    extracted_id STRING,                     -- From statement info parsing
    order_id BIGINT,                        -- If applicable
    listing_id BIGINT,                      -- If applicable
    transaction_id BIGINT,                  -- If applicable
    
    -- Transaction Classification
    transaction_type STRING,                 -- Sale, Fee, Refund, etc.
    transaction_title STRING,
    revenue_type STRING,                     -- Revenue, Cost, Transfer
    fee_type STRING,                        -- Processing, Listing, etc.
    id_type STRING,                         -- Order ID, Listing ID, etc.
    info_description STRING,
    
    -- Financial Measures
    gross_amount DECIMAL(15,2),
    fees_and_taxes DECIMAL(15,2),
    net_amount DECIMAL(15,2),
    tax_details DECIMAL(15,2),
    
    -- USD Converted
    gross_amount_usd DECIMAL(15,2),
    net_amount_usd DECIMAL(15,2),
    exchange_rate DECIMAL(15,8),
    
    -- Flags
    is_revenue BOOLEAN,
    is_expense BOOLEAN,
    is_fee BOOLEAN,
    is_tax BOOLEAN,
    is_refund BOOLEAN,
    
    -- Raw Data
    original_info STRING,                    -- Original info column
    
    -- Audit
    created_timestamp TIMESTAMP,
    updated_timestamp TIMESTAMP,
    data_source STRING                       -- statement
);
```

### 3. FACT_DEPOSITS
**Purpose**: Bank deposits và cash flow tracking  
**Source**: `deposits` dataset
**Grain**: One row per deposit

```sql
CREATE TABLE fact_deposits (
    deposit_key BIGINT PRIMARY KEY,          -- Surrogate key
    
    -- Dimension Keys
    deposit_date_key INTEGER,                -- FK to dim_time
    currency_key INTEGER,                    -- FK to dim_currency
    
    -- Deposit Details
    deposit_amount DECIMAL(15,2),
    deposit_status STRING,
    bank_account_ending_digits INTEGER,
    
    -- USD Converted
    deposit_amount_usd DECIMAL(15,2),
    exchange_rate DECIMAL(15,8),
    
    -- Flags
    is_completed BOOLEAN,
    is_pending BOOLEAN,
    is_failed BOOLEAN,
    
    -- Audit
    created_timestamp TIMESTAMP,
    updated_timestamp TIMESTAMP,
    data_source STRING                       -- deposits
);
```

### 4. FACT_PAYMENTS (Optional - Detailed Payment Tracking)
**Purpose**: Detailed payment processing metrics
**Source**: `direct_checkout` dataset  
**Grain**: One row per payment transaction

```sql
CREATE TABLE fact_payments (
    payment_transaction_key BIGINT PRIMARY KEY, -- Surrogate key
    
    -- Dimension Keys  
    customer_key BIGINT,                     -- FK to dim_customer
    order_key BIGINT,                        -- FK to dim_order
    payment_date_key INTEGER,               -- FK to dim_time
    payment_method_key BIGINT,              -- FK to dim_payment
    currency_key INTEGER,                    -- FK to dim_currency
    
    -- Business Keys
    payment_id BIGINT,
    order_id BIGINT,
    
    -- Payment Amounts
    gross_amount DECIMAL(15,2),
    fees_amount DECIMAL(15,2),
    net_amount DECIMAL(15,2),
    
    -- Posted vs Adjusted
    posted_gross DECIMAL(15,2),
    posted_fees DECIMAL(15,2), 
    posted_net DECIMAL(15,2),
    adjusted_gross DECIMAL(15,2),
    adjusted_fees DECIMAL(15,2),
    adjusted_net DECIMAL(15,2),
    
    -- Multi-currency
    listing_amount DECIMAL(15,2),
    listing_currency_code STRING,
    exchange_rate DECIMAL(15,8),
    
    -- Special Amounts
    vat_amount DECIMAL(15,2),
    refund_amount DECIMAL(15,2),
    
    -- Status & Flags
    payment_status STRING,
    funds_available STRING,
    is_gift_card_applied BOOLEAN,
    order_type STRING,
    payment_type STRING,
    
    -- Audit
    created_timestamp TIMESTAMP,
    updated_timestamp TIMESTAMP,
    data_source STRING                       -- direct_checkout
);
```

---

## MASTER DATA MANAGEMENT (MDM) PRINCIPLES

### 1. Data Governance Framework

#### Hierarchy of Truth
```
1. Product Master (dim_product) ← listing dataset
2. Customer Master (dim_customer) ← sold_orders + sold_order_items  
3. Geographic Master (dim_geography) ← shipping addresses
4. Financial Master ← statement + deposits + direct_checkout
```

#### Data Quality Rules
```sql
-- Customer Data Quality Scoring
UPDATE dim_customer SET data_quality_score = (
    CASE WHEN full_name IS NOT NULL THEN 0.3 ELSE 0 END +
    CASE WHEN buyer_username IS NOT NULL THEN 0.2 ELSE 0 END +
    CASE WHEN default_country IS NOT NULL THEN 0.2 ELSE 0 END +
    CASE WHEN total_orders > 0 THEN 0.3 ELSE 0 END
);

-- Product Completeness Scoring  
ALTER TABLE dim_product ADD COLUMN completeness_score DECIMAL(3,2);
```

### 2. Slowly Changing Dimensions (SCD)

#### Type 2 Implementation for Product Master
```sql
-- When product attributes change, keep history
INSERT INTO dim_product (
    listing_id, title, price, currency_code, ...,
    effective_date, expiry_date, is_current
) VALUES (
    {listing_id}, {new_title}, {new_price}, {currency}, ...,
    CURRENT_TIMESTAMP, '9999-12-31', TRUE
);

-- Close previous record
UPDATE dim_product 
SET expiry_date = CURRENT_TIMESTAMP, is_current = FALSE
WHERE listing_id = {listing_id} AND is_current = TRUE;
```

### 3. Data Lineage & Audit
```sql
-- Add to all tables
ALTER TABLE {table_name} ADD COLUMN (
    data_source STRING,                      -- Source system
    batch_id STRING,                         -- ETL batch identifier  
    created_timestamp TIMESTAMP,
    updated_timestamp TIMESTAMP,
    created_by STRING,
    updated_by STRING
);
```

---

## BENEFITS OF THIS DESIGN

### 1. Analytics Capabilities
- **Sales Performance**: Revenue, profit, trends by product/customer/time
- **Customer Analytics**: Segmentation, lifetime value, behavior
- **Product Analytics**: Best sellers, inventory, profitability  
- **Financial Analytics**: Cash flow, fee analysis, tax reporting
- **Geographic Analytics**: Market penetration, shipping costs

### 2. Data Quality & Governance
- **Single Source of Truth** cho mỗi entity
- **Data lineage** tracking
- **Historical preservation** với SCD Type 2
- **Data quality scoring** và monitoring

### 3. Scalability & Performance
- **Star schema** optimal cho OLAP queries
- **Surrogate keys** cho performance
- **Pre-aggregated measures** trong fact tables
- **Partitioning strategy** theo time dimensions

### 4. Business Intelligence Ready
- **Dimensional modeling** chuẩn Kimball
- **Conformed dimensions** across fact tables  
- **Time intelligence** built-in
- **Multi-currency support**

---

## IMPLEMENTATION ROADMAP

### Phase 1: Core Dimensions (Weeks 1-2)
1. dim_time (static reference data)
2. dim_product (từ listing)  
3. dim_customer (từ orders)

### Phase 2: Primary Facts (Weeks 3-4)  
1. fact_sales (primary business process)
2. fact_financial_transactions

### Phase 3: Extended Analytics (Weeks 5-6)
1. dim_geography, dim_payment
2. fact_deposits, fact_payments
3. Data quality framework

### Phase 4: Advanced Features (Weeks 7-8)
1. SCD Type 2 implementation
2. Exchange rate management
3. Customer segmentation
4. Performance optimization

This design provides a robust, scalable foundation for Etsy business analytics while maintaining data integrity and enabling sophisticated business intelligence capabilities.
