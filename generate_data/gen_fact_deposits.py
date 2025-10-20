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
        
        # Load dim_time for date validation
        reference_data['dim_time'] = pd.read_csv(data_path / 'dim_time.csv')
        
        logger.info(f"✅ Loaded reference data:")
        logger.info(f"   - dim_time: {len(reference_data['dim_time'])} rows")
        
        return reference_data
        
    except Exception as e:
        logger.error(f"❌ Failed to load reference data: {e}")
        raise

def generate_deposits_data() -> pd.DataFrame:
    """Generate deposits data from 01-01-2024 to 30-09-2025 (excluding 01-01-2025 to 31-01-2025)"""
    try:
        logger.info("Generating deposits data...")
        
        # Load reference data
        ref_data = load_reference_data()
        available_times = ref_data['dim_time'].to_dict('records')
        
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
        
        # Generate deposits for each available date
        deposits = []
        deposit_key = 18  # Start from 18
        
        # Bank account ending digits options
        bank_accounts = [2011, 2022, 2033, 2044, 2055, 2066, 2077, 2088, 2099]
        
        for time_info in filtered_times:
            # Not every day has deposits - simulate realistic banking patterns
            # Weekdays have higher chance of deposits, weekends lower
            full_date = pd.to_datetime(str(time_info['time_key']), format='%Y%m%d')
            day_of_week = full_date.weekday()  # 0=Monday, 6=Sunday
            
            # Probability of having deposits on this day
            if day_of_week < 5:  # Weekdays (Monday-Friday)
                deposit_probability = 0.85  # 85% chance
            else:  # Weekends
                deposit_probability = 0.15  # 15% chance
            
            # Check if this day should have deposits
            if random.random() < deposit_probability:
                # Number of deposits per day (1-3, mostly 1-2)
                num_deposits = random.choices([1, 2, 3], weights=[60, 30, 10])[0]
                
                for _ in range(num_deposits):
                    # Generate deposit amount (realistic range: $50-$500)
                    deposit_amount = round(random.uniform(50.0, 500.0), 2)
                    
                    # All deposits are "Executed" status
                    deposit_status = "Executed"
                    
                    # Select random bank account
                    bank_account = random.choice(bank_accounts)
                    
                    # Current timestamp
                    current_time = datetime.now()
                    
                    deposit_record = {
                        'deposit_key': deposit_key,
                        'deposit_date_key': time_info['time_key'],
                        'deposit_amount': deposit_amount,
                        'deposit_status': deposit_status,
                        'bank_account_ending_digits': bank_account,
                        'created_timestamp': current_time,
                        'updated_timestamp': current_time,
                        'data_source': 'deposits',
                        'batch_id': f'batch_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
                    }
                    deposits.append(deposit_record)
                    deposit_key += 1
        
        # Create DataFrame
        deposits_df = pd.DataFrame(deposits)
        
        logger.info(f"✅ Generated deposits data:")
        logger.info(f"   - Total deposits: {len(deposits_df)}")
        logger.info(f"   - Date range: {deposits_df['deposit_date_key'].min()} to {deposits_df['deposit_date_key'].max()}")
        logger.info(f"   - Amount range: ${deposits_df['deposit_amount'].min():.2f} to ${deposits_df['deposit_amount'].max():.2f}")
        logger.info(f"   - Average amount: ${deposits_df['deposit_amount'].mean():.2f}")
        
        return deposits_df
        
    except Exception as e:
        logger.error(f"❌ Failed to generate deposits data: {e}")
        raise

def validate_data(df: pd.DataFrame) -> bool:
    """Validate generated deposits data"""
    try:
        logger.info("Validating deposits data...")
        
        # Check required columns
        required_columns = [
            'deposit_key', 'deposit_date_key', 'deposit_amount', 
            'deposit_status', 'bank_account_ending_digits',
            'created_timestamp', 'updated_timestamp', 'data_source', 'batch_id'
        ]
        
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            logger.error(f"❌ Missing required columns: {missing_columns}")
            return False
        
        # Check for duplicate deposit_key
        if df['deposit_key'].duplicated().any():
            logger.error("❌ Duplicate deposit_key found")
            return False
        
        # Check for null values in required fields
        null_checks = [
            ('deposit_key', df['deposit_key'].isnull().any()),
            ('deposit_date_key', df['deposit_date_key'].isnull().any()),
            ('deposit_amount', df['deposit_amount'].isnull().any()),
            ('deposit_status', df['deposit_status'].isnull().any()),
            ('bank_account_ending_digits', df['bank_account_ending_digits'].isnull().any())
        ]
        
        for field, has_nulls in null_checks:
            if has_nulls:
                logger.error(f"❌ Null values found in {field}")
                return False
        
        # Check deposit_amount is positive
        if (df['deposit_amount'] <= 0).any():
            logger.error("❌ Non-positive deposit_amount found")
            return False
        
        # Check deposit_status
        valid_statuses = ['Executed']
        invalid_statuses = df[~df['deposit_status'].isin(valid_statuses)]
        if not invalid_statuses.empty:
            logger.error(f"❌ Invalid deposit_status values: {invalid_statuses['deposit_status'].unique()}")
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
        numeric_columns = ['deposit_key', 'deposit_date_key', 'bank_account_ending_digits']
        for col in numeric_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce').astype('Int64')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to numeric: {e}")
        
        # Handle decimal columns
        decimal_columns = ['deposit_amount']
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
    """Insert deposits data into PostgreSQL"""
    try:
        logger.info("Inserting deposits data into PostgreSQL...")
        
        if df.empty:
            logger.warning("⚠️ No deposits data to insert")
            return True
        
        logger.info(f"Inserting {len(df)} rows into fact_deposits...")
        if client.load_dataframe_to_table(df, 'fact_deposits', if_exists='append'):
            logger.info("✅ fact_deposits inserted successfully")
            return True
        else:
            logger.error("❌ Failed to insert fact_deposits")
            return False
        
    except Exception as e:
        logger.error(f"❌ Failed to insert data: {e}")
        return False

def main():
    """Main function"""
    try:
        logger.info("🚀 Starting deposits generation...")
        
        # Generate deposits data
        deposits_df = generate_deposits_data()
        
        # Clean data for PostgreSQL
        deposits_df = clean_dataframe_for_postgres(deposits_df, 'fact_deposits')
        
        # Validate data
        if not validate_data(deposits_df):
            logger.error("❌ Data validation failed")
            return False
        
        # Initialize PostgreSQL client
        logger.info("Connecting to PostgreSQL...")
        client = PostgreSQLClient()
        
        if not client.connect():
            logger.error("❌ Failed to connect to PostgreSQL")
            return False
        
        # Insert data
        if not insert_data_to_postgres(client, deposits_df):
            logger.error("❌ Failed to insert data")
            return False
        
        # Get final summary
        logger.info("📋 Final Summary:")
        summary = client.get_database_summary()
        if 'fact_deposits' in summary:
            logger.info(f"✅ fact_deposits: {summary['fact_deposits']:,} rows")
        
        # Disconnect
        client.disconnect()
        
        logger.info("🎉 Deposits generation completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Script failed: {e}")
        import traceback
        logger.error(f"❌ Full error: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
