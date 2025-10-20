-- =====================================================================================
-- ADD BANK TABLES TO EXISTING SCHEMA
-- =====================================================================================
-- This script adds bank-related tables to the existing Etsy data warehouse
-- Run this after the main create_postgres_tables.sql
-- =====================================================================================

-- =====================================================================================
-- 1. BANK ACCOUNT DIMENSION TABLE
-- =====================================================================================
CREATE TABLE IF NOT EXISTS dim_bank_account (
    -- Primary Key
    bank_account_key BIGSERIAL PRIMARY KEY,

    -- Business Key
    account_number TEXT NOT NULL UNIQUE,

    -- Account Information
    account_name TEXT NOT NULL,
    opening_date DATE,

    -- Customer Information
    cif_number TEXT,       -- Customer Identification Number
    customer_address TEXT, -- Full address from bank records

    -- Account Status
    is_active BOOLEAN DEFAULT TRUE,
    currency_code VARCHAR(3) DEFAULT 'VND',

    -- Audit Fields
    created_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- =====================================================================================
-- 2. BANK TRANSACTIONS FACT TABLE
-- =====================================================================================
CREATE TABLE IF NOT EXISTS fact_bank_transactions (
    -- Primary Key
    bank_transaction_key BIGSERIAL PRIMARY KEY,

    -- Dimension Foreign Keys
    bank_account_key BIGINT REFERENCES dim_bank_account(bank_account_key),
    transaction_date_key INTEGER REFERENCES dim_time(time_key),

    -- Business Keys
    reference_number TEXT NOT NULL,        -- TF250922206699656
    account_number TEXT NOT NULL,          -- 8007041138769

    -- Transaction Details
    transaction_description TEXT,          -- Diễn giải

    -- Financial Measures
    credit_amount DECIMAL(15,2),           -- Phát sinh có
    debit_amount DECIMAL(15,2),            -- Phát sinh nợ
    balance_after_transaction DECIMAL(15,2), -- Số dư sau giao dịch

    -- Transaction Classification
    is_business_related BOOLEAN DEFAULT TRUE,

    -- Audit Fields
    data_source VARCHAR(50) DEFAULT 'bank_statement',
    batch_id VARCHAR(100)
);

-- =====================================================================================
-- 3. PERFORMANCE INDEXES
-- =====================================================================================

-- Bank Account Dimension Indexes
CREATE INDEX IF NOT EXISTS idx_dim_bank_account_number ON dim_bank_account(account_number);
CREATE INDEX IF NOT EXISTS idx_dim_bank_account_active ON dim_bank_account(is_active);

-- Bank Transactions Fact Indexes
CREATE INDEX IF NOT EXISTS idx_fact_bank_transactions_date ON fact_bank_transactions(transaction_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_bank_transactions_account ON fact_bank_transactions(bank_account_key);
CREATE INDEX IF NOT EXISTS idx_fact_bank_transactions_reference ON fact_bank_transactions(reference_number);
CREATE INDEX IF NOT EXISTS idx_fact_bank_transactions_composite ON fact_bank_transactions(transaction_date_key, bank_account_key);

-- =====================================================================================
-- 4. SAMPLE DATA INSERTION
-- =====================================================================================

-- Insert sample bank account
INSERT INTO dim_bank_account (
    account_number,
    account_name,
    opening_date,
    cif_number,
    customer_address,
    is_active,
    currency_code
) VALUES (
    '8007041138769',
    'NGUYEN HOANG TRAM ANH',
    '2020-09-05',
    '00402845',
    'Tổ 7, Khu Phố Tân Phú, Phú Mỹ, Phú Mỹ, Bà Rịa - Vũng Tàu, Vietnam',
    TRUE,
    'VND'
) ON CONFLICT (account_number) DO NOTHING;

-- Insert sample bank transactions
INSERT INTO fact_bank_transactions (
    bank_account_key,
    transaction_date_key,
    reference_number,
    account_number,
    transaction_description,
    credit_amount,
    debit_amount,
    balance_after_transaction,
    is_business_related,
    data_source,
    batch_id
) VALUES
(
    (SELECT bank_account_key FROM dim_bank_account WHERE account_number = '8007041138769'),
    20250922, -- 22/09/2025
    'TF250922206699656',
    '8007041138769',
    'MBVCB.11021447075.5265BFTVG21MJQMA.ck.CT tu 0921000719917 NGUYEN HOANG TRAM ANH toi 0944366148 NGUYEN HOANG TRAM ANH tai BVBANK TIMO',
    5000000,
    NULL,
    5000009,
    TRUE,
    'bank_statement',
    'batch_20250101_120000'
),
(
    (SELECT bank_account_key FROM dim_bank_account WHERE account_number = '8007041138769'),
    20250924, -- 24/09/2025
    'TF250924267547940',
    '8007041138769',
    'Ck chart video daisy hanging crochet',
    NULL,
    210000,
    4790009,
    TRUE,
    'bank_statement',
    'batch_20250101_120000'
),
(
    (SELECT bank_account_key FROM dim_bank_account WHERE account_number = '8007041138769'),
    20250928, -- 28/09/2025
    'TF250928208846396',
    '8007041138769',
    'TXO_GTC_XR01 6222 spvl chart quay xuongrongtraitim',
    NULL,
    300000,
    4490009,
    TRUE,
    'bank_statement',
    'batch_20250101_120000'
) ON CONFLICT DO NOTHING;

-- =====================================================================================
-- 5. COMMENTS AND DOCUMENTATION
-- =====================================================================================

COMMENT ON TABLE dim_bank_account IS 'Bank account dimension table containing account information and customer details';
COMMENT ON TABLE fact_bank_transactions IS 'Bank transactions fact table containing all financial transactions';

COMMENT ON COLUMN dim_bank_account.bank_account_key IS 'Surrogate key for bank account dimension';
COMMENT ON COLUMN dim_bank_account.account_number IS 'Business key - unique bank account number';
COMMENT ON COLUMN dim_bank_account.account_name IS 'Name of the account holder';
COMMENT ON COLUMN dim_bank_account.opening_date IS 'Date when the account was opened';
COMMENT ON COLUMN dim_bank_account.cif_number IS 'Customer Identification Number from bank records';
COMMENT ON COLUMN dim_bank_account.customer_address IS 'Full address of the customer from bank records';
COMMENT ON COLUMN dim_bank_account.is_active IS 'Whether the account is currently active';
COMMENT ON COLUMN dim_bank_account.currency_code IS 'Currency code (VND for Vietnamese Dong)';

COMMENT ON COLUMN fact_bank_transactions.bank_transaction_key IS 'Surrogate key for bank transaction fact';
COMMENT ON COLUMN fact_bank_transactions.bank_account_key IS 'Foreign key to dim_bank_account';
COMMENT ON COLUMN fact_bank_transactions.transaction_date_key IS 'Foreign key to dim_time (YYYYMMDD format)';
COMMENT ON COLUMN fact_bank_transactions.reference_number IS 'Bank transaction reference number';
COMMENT ON COLUMN fact_bank_transactions.account_number IS 'Bank account number for this transaction';
COMMENT ON COLUMN fact_bank_transactions.transaction_description IS 'Description of the transaction';
COMMENT ON COLUMN fact_bank_transactions.credit_amount IS 'Amount credited to the account (NULL if debit transaction)';
COMMENT ON COLUMN fact_bank_transactions.debit_amount IS 'Amount debited from the account (NULL if credit transaction)';
COMMENT ON COLUMN fact_bank_transactions.balance_after_transaction IS 'Account balance after this transaction';
COMMENT ON COLUMN fact_bank_transactions.is_business_related IS 'Whether this transaction is related to business operations';
COMMENT ON COLUMN fact_bank_transactions.data_source IS 'Source system for this transaction data';
COMMENT ON COLUMN fact_bank_transactions.batch_id IS 'Batch identifier for data loading';

-- =====================================================================================
-- 6. VERIFICATION QUERIES
-- =====================================================================================

-- Verify table creation and sample data
SELECT 'dim_bank_account' as table_name, COUNT(*) as row_count FROM dim_bank_account
UNION ALL
SELECT 'fact_bank_transactions' as table_name, COUNT(*) as row_count FROM fact_bank_transactions;

-- Verify sample data
SELECT 
    ba.account_number,
    ba.account_name,
    ba.is_active,
    COUNT(bt.bank_transaction_key) as transaction_count
FROM dim_bank_account ba
LEFT JOIN fact_bank_transactions bt ON ba.bank_account_key = bt.bank_account_key
GROUP BY ba.account_number, ba.account_name, ba.is_active
ORDER BY ba.account_number;
