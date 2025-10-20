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
    """Load reference data from CSV files"""
    try:
        logger.info("Loading reference data from CSV files...")
        
        data_path = Path(__file__).parent.parent / 'data' / 'warehouse'
        
        reference_data = {}
        
        # Load dimension tables
        reference_data['dim_time'] = pd.read_csv(data_path / 'dim_time.csv')
        reference_data['dim_customer'] = pd.read_csv(data_path / 'dim_customer.csv')
        reference_data['dim_order'] = pd.read_csv(data_path / 'dim_order.csv')
        reference_data['dim_product'] = pd.read_csv(data_path / 'dim_product.csv')
        
        logger.info(f"✅ Loaded reference data:")
        logger.info(f"   - dim_time: {len(reference_data['dim_time'])} rows")
        logger.info(f"   - dim_customer: {len(reference_data['dim_customer'])} rows")
        logger.info(f"   - dim_order: {len(reference_data['dim_order'])} rows")
        logger.info(f"   - dim_product: {len(reference_data['dim_product'])} rows")
        
        return reference_data
        
    except Exception as e:
        logger.error(f"❌ Failed to load reference data: {e}")
        raise

def generate_financial_transactions_data() -> pd.DataFrame:
    """Generate financial transactions data from 01-01-2024 to 30-09-2025 (excluding 01-01-2025 to 31-01-2025)"""
    try:
        logger.info("Generating financial transactions data...")
        
        # Load reference data
        ref_data = load_reference_data()
        available_times = ref_data['dim_time'].to_dict('records')
        available_customers = ref_data['dim_customer']['customer_key'].tolist()
        available_orders = ref_data['dim_order'][['order_key', 'order_id']].to_dict('records')
        available_products = ref_data['dim_product']['product_key'].tolist()
        
        # Filter available times: 01-01-2024 to 30-09-2025, excluding 01-01-2025 to 31-01-2025
        filtered_times = []
        for time_info in available_times:
            time_key = time_info['time_key']
            full_date = pd.to_datetime(str(time_key), format='%Y%m%d')
            
            # Include dates from 2024-01-01 to 2024-12-31
            if full_date >= pd.to_datetime('2024-01-01') and full_date <= pd.to_datetime('2024-12-31'):
                filtered_times.append(time_info)
            # Include dates from 2025-02-01 to 2025-09-30
            elif full_date >= pd.to_datetime('2025-02-01') and full_date <= pd.to_datetime('2025-09-30'):
                filtered_times.append(time_info)
        
        logger.info(f"📅 Filtered time range: {len(filtered_times)} available dates")
        logger.info(f"   - From: 2024-01-01 to 2024-12-31")
        logger.info(f"   - From: 2025-02-01 to 2025-09-30")
        logger.info(f"   - Excluded: 2025-01-01 to 2025-01-31")
        
        # Transaction types and their characteristics
        transaction_types = {
            'Deposit': {'id_type': 'Transaction ID', 'revenue_type': 'Transfer', 'fee_type': None, 'amount_range': (100, 1000)},
            'Fee': {'id_type': 'Transaction ID', 'revenue_type': 'Cost', 'fee_type': 'Processing', 'amount_range': (0.5, 50)},
            'Marketing': {'id_type': 'Transaction ID', 'revenue_type': 'Cost', 'fee_type': 'Transaction', 'amount_range': (10, 200)},
            'Payment': {'id_type': 'Order ID', 'revenue_type': 'Transfer', 'fee_type': None, 'amount_range': (20, 500)},
            'Refund': {'id_type': 'Order ID', 'revenue_type': 'Transfer', 'fee_type': None, 'amount_range': (10, 300)},
            'Sale': {'id_type': 'Order ID', 'revenue_type': 'Revenue', 'fee_type': None, 'amount_range': (15, 400)},
            'Tax': {'id_type': 'Transaction ID', 'revenue_type': 'Cost', 'fee_type': 'Transaction', 'amount_range': (1, 30)},
            'VAT': {'id_type': 'Transaction ID', 'revenue_type': 'Cost', 'fee_type': 'Transaction', 'amount_range': (2, 40)}
        }
        
        # Generate financial transactions
        transactions = []
        transaction_key = 3785  # Start from 3785
        
        # Generate monthly distribution for transactions (3800 average per month, uneven distribution)
        monthly_distribution = {}
        for time_info in filtered_times:
            full_date = pd.to_datetime(str(time_info['time_key']), format='%Y%m%d')
            month_key = f"{full_date.year}-{full_date.month:02d}"
            if month_key not in monthly_distribution:
                monthly_distribution[month_key] = []
            monthly_distribution[month_key].append(time_info)
        
        # Calculate transactions per month with uneven distribution (3800 average)
        total_months = len(monthly_distribution)
        target_avg_transactions = 3800
        total_target_transactions = target_avg_transactions * total_months
        
        # Generate uneven distribution (some months more, some less)
        month_weights = {}
        for month_key in monthly_distribution.keys():
            # Generate random weight between 0.6 and 1.4 (40% variation)
            weight = random.uniform(0.6, 1.4)
            month_weights[month_key] = weight
        
        # Normalize weights to ensure total equals target
        total_weight = sum(month_weights.values())
        normalized_weights = {k: v/total_weight for k, v in month_weights.items()}
        
        # Calculate transactions per month
        monthly_transaction_counts = {}
        total_allocated = 0
        
        for month_key, weight in normalized_weights.items():
            month_transactions = int(target_avg_transactions * weight)
            monthly_transaction_counts[month_key] = month_transactions
            total_allocated += month_transactions
        
        # Distribute remaining transactions to random months
        remaining_transactions = total_target_transactions - total_allocated
        if remaining_transactions > 0:
            months_list = list(monthly_transaction_counts.keys())
            for _ in range(int(remaining_transactions)):
                random_month = random.choice(months_list)
                monthly_transaction_counts[random_month] += 1
        
        logger.info(f"📊 Target: {target_avg_transactions} transactions/month average")
        logger.info(f"📊 Total target: {total_target_transactions} transactions across {total_months} months")
        logger.info(f"📊 Actual distribution:")
        
        # Transaction type distribution (even distribution with Marketing slightly more)
        transaction_type_weights = {
            'Deposit': 1.0,
            'Fee': 1.0,
            'Marketing': 1.2,  # 20% more than others
            'Payment': 1.0,
            'Refund': 1.0,
            'Sale': 1.0,
            'Tax': 1.0,
            'VAT': 1.0
        }
        
        # Generate transactions with monthly distribution
        for month_key, month_times in monthly_distribution.items():
            month_transactions = monthly_transaction_counts[month_key]
            logger.info(f"   - {month_key}: {month_transactions} transactions ({len(month_times)} available dates)")
            
            # Create a list to store all transactions for this month
            month_transaction_list = []
            
            # Distribute transactions across days in the month
            transactions_per_day = month_transactions // len(month_times)
            remaining_transactions = month_transactions % len(month_times)
            
            for i, time_info in enumerate(month_times):
                # Base transactions per day
                num_transactions = transactions_per_day
                
                # Add remaining transactions to some days
                if i < remaining_transactions:
                    num_transactions += 1
                
                # Add some randomness (±15%)
                variation = int(num_transactions * 0.15)
                num_transactions += random.randint(-variation, variation)
                num_transactions = max(1, num_transactions)  # At least 1 transaction per day
                
                # Add this day's time_info to the list multiple times
                for _ in range(num_transactions):
                    month_transaction_list.append(time_info)
            
            # Shuffle the transactions to randomize the order
            random.shuffle(month_transaction_list)
            
            # Generate transactions for this month
            for time_info in month_transaction_list:
                # Select random transaction type with weighted distribution
                transaction_type = random.choices(
                    list(transaction_type_weights.keys()),
                    weights=list(transaction_type_weights.values())
                )[0]
                type_info = transaction_types[transaction_type]
                
                # Generate transaction_id (always generate for all types)
                transaction_id = random.randint(1000000000, 9999999999)
                
                # Initialize foreign keys as None
                customer_key = None
                order_key = None
                product_key = None
                order_id = None
                
                # Set extracted_id based on id_type
                if type_info['id_type'] == 'Order ID':
                    # Case 1: extracted_id = order_id (must have order_key and match dim_order)
                    if available_orders:
                        order_info = random.choice(available_orders)
                        order_key = order_info['order_key']
                        order_id = order_info['order_id']
                        extracted_id = str(order_id)
                        
                        # Get customer_key from available orders (if we had that data)
                        # For now, randomly assign a customer
                        customer_key = random.choice(available_customers)
                        
                        # Randomly assign product_key for order-related transactions
                        if random.random() > 0.3:  # 70% chance
                            product_key = random.choice(available_products)
                
                elif type_info['id_type'] == 'Transaction ID':
                    # Case 2: extracted_id = transaction_id (order_id and order_key are null)
                    extracted_id = str(transaction_id)
                    
                    # For transaction-based types, sometimes assign customer_key
                    if random.random() > 0.4:  # 60% chance
                        customer_key = random.choice(available_customers)
                
                else:  # Listing ID
                    # Generate listing ID (similar to product listing)
                    listing_id = random.randint(1000000000, 9999999999)
                    extracted_id = str(listing_id)
                    
                    # For listing-based transactions, assign product_key
                    if random.random() > 0.2:  # 80% chance
                        product_key = random.choice(available_products)
                
                # Generate amounts
                # Align with P&L aggregations:
                # - Revenue: transaction_type = 'Sale' -> sum(amount) (positive)
                # - Refund Cost: transaction_type = 'Refund' -> sum(ABS(amount)) (store negative to reflect outflow)
                # - Fees (Transaction/Processing/Regulatory/Listing): transaction_type = 'Fee' -> sum(ABS(fees_and_taxes))
                # - Marketing: transaction_type = 'Marketing' -> sum(ABS(fees_and_taxes))
                # - VAT subcategories: transaction_type = 'VAT' -> sum(ABS(fees_and_taxes))
                base_amount = round(random.uniform(type_info['amount_range'][0], type_info['amount_range'][1]), 2)
                if transaction_type == 'Sale':
                    amount = base_amount  # positive revenue
                    fees_and_taxes = 0.0
                elif transaction_type == 'Refund':
                    amount = -base_amount  # negative; P&L uses ABS(amount)
                    fees_and_taxes = 0.0
                elif transaction_type in ['Fee', 'Marketing', 'VAT']:
                    amount = 0.0
                    fees_and_taxes = round(base_amount * random.uniform(0.8, 1.2), 2)  # positive cost bucket
                else:
                    # Payment/Deposit/Tax or others
                    amount = base_amount
                    fees_and_taxes = 0.0
                net = round(amount - fees_and_taxes, 2)
                tax_details = round(fees_and_taxes * random.uniform(0.1, 0.3), 2) if fees_and_taxes > 0 else 0.0
                
                # Generate transaction title and description
                # Align titles to match P&L grouping logic (profit_loss_summary_table.py)
                fee_subcategories = [
                    'Transaction fee',
                    'Processing fee',
                    'Regulatory Operating fee',
                    'Listing fee'
                ]
                vat_subcategories = [
                    'auto-renew sold',
                    'shipping_transaction',
                    'Processing Fee',
                    'transaction credit',
                    'listing credit',
                    'listing',
                    'Etsy Plus subscription'
                ]
                
                if transaction_type == 'Fee':
                    chosen_fee = random.choice(fee_subcategories)
                    transaction_title = f"{chosen_fee} - Transaction {transaction_id}"
                elif transaction_type == 'VAT':
                    chosen_vat = random.choice(vat_subcategories)
                    transaction_title = f"{chosen_vat} - Transaction {transaction_id}"
                elif transaction_type == 'Marketing':
                    # P&L only checks transaction_type for Marketing; keep a clear title
                    transaction_title = f"Marketing expense - Campaign {random.choice(['Google Ads','Facebook Ads','Instagram Ads'])}"
                elif transaction_type == 'Refund':
                    transaction_title = f"Refund for Order {order_id}" if order_id else f"Refund Transaction {transaction_id}"
                elif transaction_type == 'Sale':
                    transaction_title = f"Sale - Order {order_id}" if order_id else f"Sale Transaction {transaction_id}"
                elif transaction_type == 'Payment':
                    transaction_title = f"Payment for Order {order_id}" if order_id else f"Payment Transaction {transaction_id}"
                elif transaction_type == 'Deposit':
                    transaction_title = f"Bank Deposit #{transaction_id}"
                else:  # Tax or others
                    transaction_title = f"{transaction_type} - Transaction {transaction_id}"
                
                # Generate info description
                info_descriptions = {
                    'Deposit': f"Funds deposited to account from external source",
                    'Fee': f"Platform fee/commission applied",
                    'Marketing': f"Marketing expense for customer acquisition",
                    'Payment': f"Payment received from customer" if order_id else "General payment transaction",
                    'Refund': f"Refund processed for customer" if order_id else "General refund transaction",
                    'Sale': f"Revenue from product sale" if order_id else "General sale transaction",
                    'Tax': f"Tax payment to government",
                    'VAT': f"VAT related charges"
                }
                
                info_description = info_descriptions.get(transaction_type, f"{transaction_type} transaction")
                
                # Current timestamp
                current_time = datetime.now()
                
                transaction_record = {
                    'financial_transaction_key': transaction_key,
                    'transaction_date_key': time_info['time_key'],
                    'customer_key': customer_key,
                    'order_key': order_key,
                    'product_key': product_key,
                    'extracted_id': extracted_id,
                    'order_id': order_id,
                    'transaction_id': transaction_id,
                    'transaction_type': transaction_type,
                    'transaction_title': transaction_title,
                    'revenue_type': type_info['revenue_type'],
                    'fee_type': type_info['fee_type'],
                    'id_type': type_info['id_type'],
                    'info_description': info_description,
                    'amount': amount,
                    'fees_and_taxes': fees_and_taxes,
                    'net': net,
                    'tax_details': tax_details,
                    'original_info': f"Generated transaction for {transaction_type} - {transaction_title}",
                    'created_timestamp': current_time,
                    'updated_timestamp': current_time,
                    'data_source': 'financial_transactions',
                    'batch_id': f'batch_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
                }
                transactions.append(transaction_record)
                transaction_key += 1
        
        # Create DataFrame
        transactions_df = pd.DataFrame(transactions)
        
        logger.info(f"✅ Generated financial transactions data:")
        logger.info(f"   - Total transactions: {len(transactions_df)}")
        logger.info(f"   - Date range: {transactions_df['transaction_date_key'].min()} to {transactions_df['transaction_date_key'].max()}")
        logger.info(f"   - Transaction types distribution:")
        transaction_counts = transactions_df['transaction_type'].value_counts()
        for trans_type, count in transaction_counts.items():
            percentage = (count / len(transactions_df)) * 100
            logger.info(f"     * {trans_type}: {count} ({percentage:.1f}%)")
        logger.info(f"   - ID types: {transactions_df['id_type'].value_counts().to_dict()}")
        logger.info(f"   - Amount range: ${transactions_df['amount'].min():.2f} to ${transactions_df['amount'].max():.2f}")
        logger.info(f"   - Transactions with order_key: {transactions_df['order_key'].notna().sum()}")
        logger.info(f"   - Transactions with customer_key: {transactions_df['customer_key'].notna().sum()}")
        logger.info(f"   - Transactions with product_key: {transactions_df['product_key'].notna().sum()}")
        logger.info(f"   - Key range: {transactions_df['financial_transaction_key'].min()} to {transactions_df['financial_transaction_key'].max()}")
        
        return transactions_df
        
    except Exception as e:
        logger.error(f"❌ Failed to generate financial transactions data: {e}")
        raise

def validate_data(df: pd.DataFrame) -> bool:
    """Validate generated financial transactions data"""
    try:
        logger.info("Validating financial transactions data...")
        
        # Check required columns
        required_columns = [
            'financial_transaction_key', 'transaction_date_key', 'extracted_id',
            'transaction_id', 'transaction_type', 'transaction_title', 'revenue_type',
            'fee_type', 'id_type', 'info_description', 'amount', 'fees_and_taxes',
            'net', 'tax_details', 'original_info', 'created_timestamp', 'updated_timestamp',
            'data_source', 'batch_id'
        ]
        
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            logger.error(f"❌ Missing required columns: {missing_columns}")
            return False
        
        # Check for duplicate financial_transaction_key
        if df['financial_transaction_key'].duplicated().any():
            logger.error("❌ Duplicate financial_transaction_key found")
            return False
        
        # Check for null values in required fields
        null_checks = [
            ('financial_transaction_key', df['financial_transaction_key'].isnull().any()),
            ('transaction_date_key', df['transaction_date_key'].isnull().any()),
            ('extracted_id', df['extracted_id'].isnull().any()),
            ('transaction_id', df['transaction_id'].isnull().any()),
            ('transaction_type', df['transaction_type'].isnull().any()),
            ('id_type', df['id_type'].isnull().any()),
            ('amount', df['amount'].isnull().any())
        ]
        
        for field, has_nulls in null_checks:
            if has_nulls:
                logger.error(f"❌ Null values found in {field}")
                return False
        
        # Check transaction types
        valid_types = ['Deposit', 'Fee', 'Marketing', 'Payment', 'Refund', 'Sale', 'Tax', 'VAT']
        invalid_types = df[~df['transaction_type'].isin(valid_types)]
        if not invalid_types.empty:
            logger.error(f"❌ Invalid transaction_type values: {invalid_types['transaction_type'].unique()}")
            return False
        
        # Check id_types
        valid_id_types = ['Order ID', 'Listing ID', 'Transaction ID']
        invalid_id_types = df[~df['id_type'].isin(valid_id_types)]
        if not invalid_id_types.empty:
            logger.error(f"❌ Invalid id_type values: {invalid_id_types['id_type'].unique()}")
            return False
        
        # Check extracted_id mapping rules
        # Case 1: Order ID -> extracted_id should match order_id
        order_id_cases = df[df['id_type'] == 'Order ID']
        if not order_id_cases.empty:
            order_mismatch = order_id_cases[order_id_cases['extracted_id'] != order_id_cases['order_id'].astype(str)]
            if not order_mismatch.empty:
                logger.error(f"❌ Order ID mapping mismatch: {len(order_mismatch)} cases")
                return False
        
        # Case 2: Transaction ID -> extracted_id should match transaction_id
        transaction_id_cases = df[df['id_type'] == 'Transaction ID']
        if not transaction_id_cases.empty:
            transaction_mismatch = transaction_id_cases[transaction_id_cases['extracted_id'] != transaction_id_cases['transaction_id'].astype(str)]
            if not transaction_mismatch.empty:
                logger.error(f"❌ Transaction ID mapping mismatch: {len(transaction_mismatch)} cases")
                return False
        
        # Check that Order ID transactions have order_key
        order_id_transactions = df[df['id_type'] == 'Order ID']
        if not order_id_transactions.empty:
            missing_order_key = order_id_transactions[order_id_transactions['order_key'].isnull()]
            if not missing_order_key.empty:
                logger.error(f"❌ Order ID transactions missing order_key: {len(missing_order_key)} cases")
                return False
        
        # Check that Transaction ID transactions have null order_key and order_id
        transaction_id_transactions = df[df['id_type'] == 'Transaction ID']
        if not transaction_id_transactions.empty:
            has_order_key = transaction_id_transactions[transaction_id_transactions['order_key'].notna()]
            has_order_id = transaction_id_transactions[transaction_id_transactions['order_id'].notna()]
            if not has_order_key.empty or not has_order_id.empty:
                logger.error(f"❌ Transaction ID transactions should have null order_key and order_id")
                return False
        
        logger.info("✅ Data validation passed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Data validation failed: {e}")
        return False

def clean_dataframe_for_postgres(df: pd.DataFrame, table_name: str) -> pd.DataFrame:
    """Clean DataFrame for PostgreSQL insertion"""
    try:
        logger.info(f"Cleaning {table_name} DataFrame for PostgreSQL insertion...")
        
        df_clean = df.copy()
        
        # Handle NaN values
        df_clean = df_clean.where(pd.notnull(df_clean), None)
        
        # Convert datetime columns
        datetime_columns = [col for col in df_clean.columns if 'timestamp' in col.lower()]
        for col in datetime_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_datetime(df_clean[col], errors='coerce')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to datetime: {e}")
        
        # Handle numeric columns
        numeric_columns = ['financial_transaction_key', 'transaction_date_key', 'customer_key', 'order_key', 'product_key', 'order_id', 'transaction_id']
        for col in numeric_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce').astype('Int64')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to numeric: {e}")
        
        # Handle decimal columns
        decimal_columns = ['amount', 'fees_and_taxes', 'net', 'tax_details']
        for col in decimal_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to decimal: {e}")
        
        # Handle string columns
        string_columns = [col for col in df_clean.columns if col not in datetime_columns + numeric_columns + decimal_columns]
        for col in string_columns:
            if col in df_clean.columns:
                df_clean[col] = df_clean[col].astype(str)
                df_clean[col] = df_clean[col].replace('nan', None)
        
        logger.info(f"✅ {table_name} DataFrame cleaned successfully")
        return df_clean
        
    except Exception as e:
        logger.error(f"❌ Failed to clean {table_name} DataFrame: {e}")
        raise

def insert_data_to_postgres(client: PostgreSQLClient, df: pd.DataFrame) -> bool:
    """Insert financial transactions data into PostgreSQL"""
    try:
        logger.info("Inserting financial transactions data into PostgreSQL...")
        
        if df.empty:
            logger.warning("⚠️ No financial transactions data to insert")
            return True
        
        logger.info(f"Inserting {len(df)} rows into fact_financial_transactions...")
        if client.load_dataframe_to_table(df, 'fact_financial_transactions', if_exists='append'):
            logger.info("✅ fact_financial_transactions inserted successfully")
            return True
        else:
            logger.error("❌ Failed to insert fact_financial_transactions")
            return False
        
    except Exception as e:
        logger.error(f"❌ Failed to insert data: {e}")
        return False

def main():
    """Main function"""
    try:
        logger.info("🚀 Starting financial transactions generation...")
        
        # Generate financial transactions data
        transactions_df = generate_financial_transactions_data()
        
        # Clean data for PostgreSQL
        transactions_df = clean_dataframe_for_postgres(transactions_df, 'fact_financial_transactions')
        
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
        if 'fact_financial_transactions' in summary:
            logger.info(f"✅ fact_financial_transactions: {summary['fact_financial_transactions']:,} rows")
        
        # Disconnect
        client.disconnect()
        
        logger.info("🎉 Financial transactions generation completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Script failed: {e}")
        import traceback
        logger.error(f"❌ Full error: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
