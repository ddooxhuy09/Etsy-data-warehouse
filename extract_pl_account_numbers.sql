-- SQL query to extract PL account numbers from transaction_description
-- and store them in pl_account_number column

-- Update existing records with extracted PL account numbers
UPDATE fact_bank_transactions 
SET pl_account_number = CASE 
    WHEN transaction_description LIKE '%6211%' THEN '6211'
    WHEN transaction_description LIKE '%6221%' THEN '6221'
    WHEN transaction_description LIKE '%6222%' THEN '6222'
    WHEN transaction_description LIKE '%6223%' THEN '6223'
    WHEN transaction_description LIKE '%6224%' THEN '6224'
    WHEN transaction_description LIKE '%6225%' THEN '6225'
    WHEN transaction_description LIKE '%6273%' THEN '6273'
    WHEN transaction_description LIKE '%6411%' THEN '6411'
    WHEN transaction_description LIKE '%6412%' THEN '6412'
    WHEN transaction_description LIKE '%6413%' THEN '6413'
    WHEN transaction_description LIKE '%6414%' THEN '6414'
    WHEN transaction_description LIKE '%6421%' THEN '6421'
    WHEN transaction_description LIKE '%6428%' THEN '6428'
    ELSE NULL
END
WHERE transaction_description ~ '6211|6221|6222|6223|6224|6225|6273|6411|6412|6413|6414|6421|6428';

-- Alternative query using REGEXP to extract the 4-digit numbers
UPDATE fact_bank_transactions 
SET pl_account_number = REGEXP_REPLACE(transaction_description, '.*?(\d{4}).*', '\1')
WHERE transaction_description ~ '\d{4}'
AND REGEXP_REPLACE(transaction_description, '.*?(\d{4}).*', '\1') IN ('6211', '6221', '6222', '6223', '6224', '6225', '6273', '6411', '6412', '6413', '6414', '6421', '6428');

-- Query to verify the results
SELECT 
    transaction_key,
    transaction_description,
    pl_account_number,
    debit_amount,
    credit_amount
FROM fact_bank_transactions 
WHERE pl_account_number IS NOT NULL
ORDER BY pl_account_number, transaction_key;

-- Count by PL account number
SELECT 
    pl_account_number,
    COUNT(*) as transaction_count,
    SUM(debit_amount) as total_debit,
    SUM(credit_amount) as total_credit
FROM fact_bank_transactions 
WHERE pl_account_number IS NOT NULL
GROUP BY pl_account_number
ORDER BY pl_account_number;
