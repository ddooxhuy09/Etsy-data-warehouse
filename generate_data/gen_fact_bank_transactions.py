import pandas as pd
import logging
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
import random
from typing import Dict, List, Tuple

# Add src to path to import modules
sys.path.append(str(Path(__file__).parent.parent / 'src'))

from storage.postgres_client import PostgreSQLClient
from sqlalchemy import text

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_reference_data() -> Dict[str, pd.DataFrame]:
    """Load reference data from database"""
    try:
        logger.info("Loading reference data from database...")
        
        client = PostgreSQLClient()
        if client.connect():
            reference_data = {}
            
            # Load from database
            reference_data['dim_bank_account'] = pd.read_sql('SELECT * FROM dim_bank_account', client.engine)
            reference_data['dim_time'] = pd.read_sql('SELECT * FROM dim_time', client.engine)
            
            client.disconnect()
            
            logger.info(f"✅ Loaded reference data from database:")
            logger.info(f"   - dim_bank_account: {len(reference_data['dim_bank_account'])} rows")
            logger.info(f"   - dim_time: {len(reference_data['dim_time'])} rows")
            
            return reference_data
        else:
            raise Exception("Failed to connect to database")
            
    except Exception as e:
        logger.error(f"❌ Failed to load reference data: {e}")
        raise

def generate_bank_transactions_data() -> pd.DataFrame:
    """Generate bank transactions data from 01-01-2024 to 30-09-2025"""
    try:
        logger.info("Generating bank transactions data...")
        
        # Load reference data
        ref_data = load_reference_data()
        available_times = ref_data['dim_time'].to_dict('records')
        bank_accounts = ref_data['dim_bank_account'].to_dict('records')
        
        # Filter available times: 01-01-2024 to 30-09-2025
        filtered_times = []
        for time_info in available_times:
            time_key = time_info['time_key']
            full_date = pd.to_datetime(str(time_key), format='%Y%m%d')
            
            # Include dates from 2024-01-01 to 2025-09-30
            if full_date >= pd.to_datetime('2024-01-01') and full_date <= pd.to_datetime('2025-09-30'):
                filtered_times.append(time_info)
        
        logger.info(f"📅 Filtered time range: {len(filtered_times)} available dates")
        logger.info(f"   - From: 2024-01-01 to 2025-09-30")
        logger.info(f"📊 Available bank accounts: {len(bank_accounts)}")
        
        # Generate bank transactions for each available date
        transactions = []
        
        # Get the next available transaction key from database
        client = PostgreSQLClient()
        if client.connect():
            try:
                with client.engine.connect() as conn:
                    result = conn.execute(text("SELECT MAX(bank_transaction_key) FROM fact_bank_transactions"))
                    max_key = result.fetchone()[0]
                    transaction_key = (max_key + 1) if max_key is not None else 1
                    logger.info(f"📊 Starting bank_transaction_key from: {transaction_key}")
            except Exception as e:
                logger.warning(f"⚠️ Could not get max key from database: {e}")
                transaction_key = 1
            finally:
                client.disconnect()
        else:
            transaction_key = 1
        
        # Track account usage to ensure all accounts are used
        account_usage_count = {acc['bank_account_key']: 0 for acc in bank_accounts}
        logger.info(f"📊 Tracking usage for {len(account_usage_count)} bank accounts")
        
        # Transaction types and descriptions (Vietnamese banking context)
        transaction_descriptions = {
            'credit': [
                "MBVCB.11021447075.5265BFTVG21MJQMA.ck.CT tu 0921000719917 NGUYEN HOANG TRAM ANH toi 0944366148 NGUYEN HOANG TRAM ANH tai BVBANK TIMO",
                "Ck chart video daisy hanging crochet",
                "Ck doanh thu ban hang Etsy",
                "Ck tien ban san pham thang",
                "Ck tu tai khoan khac",
                "Ck tien ban handmade",
                "Ck doanh thu online",
                "Ck tien ban crochet",
                "Ck tu nguoi mua",
                "Ck tien ban craft",
                "Ck doanh thu thang",
                "Ck tien ban handmade items",
                "Ck tu Etsy payment",
                "Ck tien ban crochet items",
                "Ck doanh thu craft",
                "Ck tien ban handmade products",
                "Ck tu customer payment",
                "Ck tien ban crochet products",
                "Ck doanh thu online store",
                "Ck tien ban craft items"
            ],
            'debit': [
                "TXN_ABC_XY02 6211",
                "TXN_DEF_YZ03 6221", 
                "TXN_GHI_AB04 6222",
                "TXN_JKL_CD05 6223",
                "TXN_MNO_EF06 6224",
                "TXN_PQR_GH07 6225",
                "TXN_STU_IJ08 6273",
                "TXN_VWX_KL09 6411",
                "TXN_YZA_MN10 6412",
                "TXN_BCD_OP11 6413",
                "TXN_EFG_QR12 6414",
                "TXN_HIJ_ST13 6421",
                "TXN_KLM_UV14 6428",
                "TXN_ABC_XY02 6211 Ck mua nguyen lieu thuc hien",
                "TXN_DEF_YZ03 6221 Ck mua yarn cho san pham",
                "TXN_GHI_AB04 6222 Ck mua tools crochet",
                "TXN_JKL_CD05 6223 Ck mua packaging materials",
                "TXN_MNO_EF06 6224 Ck mua supplies handmade",
                "TXN_PQR_GH07 6225 Ck mua craft materials",
                "TXN_STU_IJ08 6273 Ck mua yarn colors",
                "TXN_VWX_KL09 6411 Ck mua crochet hooks",
                "TXN_YZA_MN10 6412 Ck mua packaging supplies",
                "TXN_BCD_OP11 6413 Ck mua handmade supplies",
                "TXN_EFG_QR12 6414 Ck mua craft tools",
                "TXN_HIJ_ST13 6421 Ck mua yarn skeins",
                "TXN_KLM_UV14 6428 Ck mua crochet patterns",
                "TXN_ABC_XY02 6211 Ck mua shipping materials",
                "TXN_DEF_YZ03 6221 Ck mua handmade tools",
                "TXN_GHI_AB04 6222 Ck mua craft supplies",
                "TXN_JKL_CD05 6223 Ck mua yarn bundles",
                "TXN_MNO_EF06 6224 Ck mua crochet accessories",
                "TXN_PQR_GH07 6225 Ck mua packaging tools"
            ]
        }
        
        for time_info in filtered_times:
            # Not every day has transactions - simulate realistic banking patterns
            # Weekdays have higher chance of transactions, weekends lower
            full_date = pd.to_datetime(str(time_info['time_key']), format='%Y%m%d')
            day_of_week = full_date.weekday()  # 0=Monday, 6=Sunday
            
            # Probability of having transactions on this day
            if day_of_week < 5:  # Weekdays (Monday-Friday)
                transaction_probability = 0.90  # 90% chance
            else:  # Weekends
                transaction_probability = 0.30  # 30% chance
            
            # Check if this day should have transactions
            if random.random() < transaction_probability:
                # Number of transactions per day (1-5, mostly 1-3)
                num_transactions = random.choices([1, 2, 3, 4, 5], weights=[40, 30, 20, 8, 2])[0]
                
                # Track running balance for each account
                account_balances = {}
                
                for _ in range(num_transactions):
                    # Select bank account with smart distribution to ensure all accounts are used
                    # Calculate how many transactions we've generated so far
                    transactions_generated_so_far = transaction_key - 1
                    
                    if transactions_generated_so_far < len(bank_accounts):
                        # First round: assign one transaction to each account
                        bank_account = bank_accounts[transactions_generated_so_far]
                        account_key = bank_account['bank_account_key']
                        account_number = bank_account['account_number']
                    else:
                        # Subsequent rounds: weighted selection favoring less-used accounts
                        # Get accounts with minimum usage
                        min_usage = min(account_usage_count.values())
                        underused_accounts = [acc for acc in bank_accounts 
                                            if account_usage_count[acc['bank_account_key']] <= min_usage + 1]
                        
                        # Select from underused accounts (70% chance) or random (30% chance)
                        if random.random() < 0.7 and len(underused_accounts) > 0:
                            bank_account = random.choice(underused_accounts)
                        else:
                            bank_account = random.choice(bank_accounts)
                        
                        account_key = bank_account['bank_account_key']
                        account_number = bank_account['account_number']
                    
                    # Update usage count
                    account_usage_count[account_key] += 1
                    
                    # Initialize balance if not exists
                    if account_key not in account_balances:
                        # Start with a random balance between 1M-10M VND
                        account_balances[account_key] = random.uniform(1000000, 10000000)
                    
                    # Generate reference number (TF + date + random digits)
                    date_str = full_date.strftime('%y%m%d')
                    random_digits = random.randint(100000000, 999999999)
                    reference_number = f"TF{date_str}{random_digits}"
                    
                    # Determine transaction type (60% credit, 40% debit for business accounts)
                    is_credit = random.random() < 0.60
                    
                    if is_credit:
                        # Credit transaction (money coming in)
                        credit_amount = round(random.uniform(100000, 5000000), 0)  # 100K-5M VND
                        debit_amount = None
                        transaction_description = random.choice(transaction_descriptions['credit'])
                        account_balances[account_key] += credit_amount
                    else:
                        # Debit transaction (money going out)
                        debit_amount = round(random.uniform(50000, 2000000), 0)  # 50K-2M VND
                        credit_amount = None
                        transaction_description = random.choice(transaction_descriptions['debit'])
                        account_balances[account_key] -= debit_amount
                    
                    # Ensure balance doesn't go negative
                    if account_balances[account_key] < 0:
                        account_balances[account_key] = random.uniform(100000, 1000000)  # Reset to positive
                    
                    balance_after_transaction = round(account_balances[account_key], 0)
                    
                    # All transactions are business related
                    is_business_related = True
                    
                    # Current timestamp
                    current_time = datetime.now()
                    
                    # Generate batch_id
                    batch_id = f"batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    
                    transaction_record = {
                        'bank_transaction_key': transaction_key,
                        'bank_account_key': account_key,
                        'transaction_date_key': time_info['time_key'],
                        'reference_number': reference_number,
                        'account_number': account_number,
                        'transaction_description': transaction_description,
                        'credit_amount': credit_amount,
                        'debit_amount': debit_amount,
                        'balance_after_transaction': balance_after_transaction,
                        'is_business_related': is_business_related,
                        'data_source': 'bank_statement',
                        'batch_id': batch_id
                    }
                    transactions.append(transaction_record)
                    transaction_key += 1
        
        # Create DataFrame
        transactions_df = pd.DataFrame(transactions)
        
        logger.info(f"✅ Generated bank transactions data:")
        logger.info(f"   - Total transactions: {len(transactions_df)}")
        logger.info(f"   - Date range: {transactions_df['transaction_date_key'].min()} to {transactions_df['transaction_date_key'].max()}")
        
        # Account usage statistics
        accounts_used = len([count for count in account_usage_count.values() if count > 0])
        total_accounts = len(account_usage_count)
        min_transactions_per_account = min(account_usage_count.values())
        max_transactions_per_account = max(account_usage_count.values())
        avg_transactions_per_account = sum(account_usage_count.values()) / len(account_usage_count)
        
        logger.info(f"📊 Account usage statistics:")
        logger.info(f"   - Accounts used: {accounts_used}/{total_accounts} ({accounts_used/total_accounts*100:.1f}%)")
        logger.info(f"   - Min transactions per account: {min_transactions_per_account}")
        logger.info(f"   - Max transactions per account: {max_transactions_per_account}")
        logger.info(f"   - Average transactions per account: {avg_transactions_per_account:.1f}")
        
        # Show accounts with zero transactions (should be 0 after our fix)
        unused_accounts = [acc_key for acc_key, count in account_usage_count.items() if count == 0]
        if unused_accounts:
            logger.warning(f"⚠️ Found {len(unused_accounts)} accounts with zero transactions: {unused_accounts[:5]}...")
        else:
            logger.info("✅ All bank accounts have at least one transaction")
        
        # Calculate credit/debit statistics
        credit_transactions = transactions_df[transactions_df['credit_amount'].notna()]
        debit_transactions = transactions_df[transactions_df['debit_amount'].notna()]
        
        logger.info(f"💳 Transaction type statistics:")
        logger.info(f"   - Credit transactions: {len(credit_transactions)}")
        logger.info(f"   - Debit transactions: {len(debit_transactions)}")
        
        if len(credit_transactions) > 0:
            logger.info(f"   - Credit amount range: {credit_transactions['credit_amount'].min():,.0f} to {credit_transactions['credit_amount'].max():,.0f} VND")
            logger.info(f"   - Average credit amount: {credit_transactions['credit_amount'].mean():,.0f} VND")
        
        if len(debit_transactions) > 0:
            logger.info(f"   - Debit amount range: {debit_transactions['debit_amount'].min():,.0f} to {debit_transactions['debit_amount'].max():,.0f} VND")
            logger.info(f"   - Average debit amount: {debit_transactions['debit_amount'].mean():,.0f} VND")
        
        return transactions_df
        
    except Exception as e:
        logger.error(f"❌ Failed to generate bank transactions data: {e}")
        raise

def validate_data(df: pd.DataFrame) -> bool:
    """Validate generated bank transactions data"""
    try:
        logger.info("Validating bank transactions data...")
        
        # Check required columns
        required_columns = [
            'bank_transaction_key', 'bank_account_key', 'transaction_date_key', 
            'reference_number', 'account_number', 'transaction_description',
            'credit_amount', 'debit_amount', 'balance_after_transaction',
            'is_business_related', 'data_source', 'batch_id'
        ]
        
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            logger.error(f"❌ Missing required columns: {missing_columns}")
            return False
        
        # Check for duplicate bank_transaction_key
        if df['bank_transaction_key'].duplicated().any():
            logger.error("❌ Duplicate bank_transaction_key found")
            return False
        
        # Check for duplicate reference_number
        if df['reference_number'].duplicated().any():
            logger.error("❌ Duplicate reference_number found")
            return False
        
        # Check that every transaction has either credit_amount or debit_amount (but not both)
        both_null = df['credit_amount'].isnull() & df['debit_amount'].isnull()
        both_filled = df['credit_amount'].notna() & df['debit_amount'].notna()
        
        if both_null.any():
            logger.error("❌ Found transactions with both credit_amount and debit_amount null")
            return False
        
        if both_filled.any():
            logger.error("❌ Found transactions with both credit_amount and debit_amount filled")
            return False
        
        # Check for null values in required fields
        null_checks = [
            ('bank_transaction_key', df['bank_transaction_key'].isnull().any()),
            ('bank_account_key', df['bank_account_key'].isnull().any()),
            ('transaction_date_key', df['transaction_date_key'].isnull().any()),
            ('reference_number', df['reference_number'].isnull().any()),
            ('account_number', df['account_number'].isnull().any()),
            ('balance_after_transaction', df['balance_after_transaction'].isnull().any())
        ]
        
        for field, has_nulls in null_checks:
            if has_nulls:
                logger.error(f"❌ Null values found in {field}")
                return False
        
        # Check amounts are positive
        credit_amounts = df['credit_amount'].dropna()
        debit_amounts = df['debit_amount'].dropna()
        
        if len(credit_amounts) > 0 and (credit_amounts <= 0).any():
            logger.error("❌ Non-positive credit_amount found")
            return False
        
        if len(debit_amounts) > 0 and (debit_amounts <= 0).any():
            logger.error("❌ Non-positive debit_amount found")
            return False
        
        # Check balance_after_transaction is positive
        if (df['balance_after_transaction'] <= 0).any():
            logger.error("❌ Non-positive balance_after_transaction found")
            return False
        
        # Check is_business_related is all True
        if not df['is_business_related'].all():
            logger.error("❌ Found transactions that are not business related")
            return False
        
        logger.info("✅ Data validation passed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Data validation failed: {e}")
        return False

def clean_dataframe_for_postgres(df: pd.DataFrame) -> pd.DataFrame:
    """Clean DataFrame for PostgreSQL insertion"""
    try:
        logger.info("Cleaning bank transactions DataFrame for PostgreSQL insertion...")
        
        df_clean = df.copy()
        
        # Handle NaN values
        df_clean = df_clean.where(pd.notnull(df_clean), None)
        
        # Handle numeric columns
        numeric_columns = ['bank_transaction_key', 'bank_account_key', 'transaction_date_key']
        for col in numeric_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce').astype('Int64')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to numeric: {e}")
        
        # Handle decimal columns
        decimal_columns = ['credit_amount', 'debit_amount', 'balance_after_transaction']
        for col in decimal_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to decimal: {e}")
        
        # Handle boolean columns
        boolean_columns = ['is_business_related']
        for col in boolean_columns:
            if col in df_clean.columns:
                df_clean[col] = df_clean[col].astype(bool)
        
        # Handle string columns
        string_columns = ['reference_number', 'account_number', 'transaction_description', 'data_source', 'batch_id']
        for col in string_columns:
            if col in df_clean.columns:
                df_clean[col] = df_clean[col].astype(str)
                df_clean[col] = df_clean[col].replace('nan', None)
        
        logger.info("✅ Bank transactions DataFrame cleaned successfully")
        return df_clean
        
    except Exception as e:
        logger.error(f"❌ Failed to clean bank transactions DataFrame: {e}")
        raise

def insert_data_to_postgres(client: PostgreSQLClient, df: pd.DataFrame) -> bool:
    """Insert bank transactions data into PostgreSQL"""
    try:
        logger.info("Inserting bank transactions data into PostgreSQL...")
        
        if df.empty:
            logger.warning("⚠️ No bank transactions data to insert")
            return True
        
        logger.info(f"Inserting {len(df)} rows into fact_bank_transactions...")
        if client.load_dataframe_to_table(df, 'fact_bank_transactions', if_exists='append'):
            logger.info("✅ fact_bank_transactions inserted successfully")
            return True
        else:
            logger.error("❌ Failed to insert fact_bank_transactions")
            return False
        
    except Exception as e:
        logger.error(f"❌ Failed to insert data: {e}")
        return False

def main():
    """Main function"""
    try:
        logger.info("🚀 Starting bank transactions generation...")
        
        # Generate bank transactions data
        transactions_df = generate_bank_transactions_data()
        
        # Clean data for PostgreSQL
        transactions_df = clean_dataframe_for_postgres(transactions_df)
        
        # Validate data
        if not validate_data(transactions_df):
            logger.error("❌ Data validation failed")
            return False
        
        # Initialize PostgreSQL client
        logger.info("Connecting to PostgreSQL...")
        client = PostgreSQLClient()
        
        if not client.connect():
            logger.error("❌ Failed to connect to PostgreSQL")
            return False
        
        # Insert data
        if not insert_data_to_postgres(client, transactions_df):
            logger.error("❌ Failed to insert data")
            return False
        
        # Get final summary
        logger.info("📋 Final Summary:")
        summary = client.get_database_summary()
        if 'fact_bank_transactions' in summary:
            logger.info(f"✅ fact_bank_transactions: {summary['fact_bank_transactions']:,} rows")
        
        # Disconnect
        client.disconnect()
        
        logger.info("🎉 Bank transactions generation completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Script failed: {e}")
        import traceback
        logger.error(f"❌ Full error: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
