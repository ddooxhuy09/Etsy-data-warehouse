import pandas as pd
import logging
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
import random
import json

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

def load_geography_data() -> pd.DataFrame:
    """Load geography data from dim_geography.csv for realistic locations"""
    try:
        csv_path = Path(__file__).parent.parent / 'data' / 'warehouse' / 'dim_geography.csv'
        logger.info(f"Loading geography data from: {csv_path}")
        
        df = pd.read_csv(csv_path)
        logger.info(f"✅ Loaded {len(df)} geography records")
        
        return df
        
    except Exception as e:
        logger.error(f"❌ Failed to load geography data: {e}")
        raise

def generate_new_customer_data(num_customers: int = 500) -> pd.DataFrame:
    """Generate new customer data for dim_customer table"""
    try:
        logger.info(f"Generating {num_customers} new customer records...")
        
        # Load geography data for realistic locations
        geography_df = load_geography_data()
        
        # Sample data for generating realistic customers
        first_names = [
            "Alex", "Jordan", "Taylor", "Casey", "Morgan", "Riley", "Avery", "Quinn",
            "Blake", "Cameron", "Drew", "Emery", "Finley", "Hayden", "Jamie", "Kendall",
            "Lane", "Parker", "Reese", "Sage", "Skyler", "Spencer", "Sydney", "Tatum",
            "Charlie", "Dakota", "Harper", "Indigo", "Phoenix", "River", "Rowan", "Sage",
            "Eden", "Ember", "Forest", "Gray", "Jade", "Kai", "Ocean", "Rain", "Sterling",
            "Winter", "Zen", "Zion", "Aria", "Briar", "Cedar", "Dawn", "Echo", "Flint"
        ]
        
        last_names = [
            "Anderson", "Brown", "Clark", "Davis", "Evans", "Foster", "Garcia", "Harris",
            "Jackson", "Johnson", "King", "Lee", "Miller", "Nelson", "Parker", "Roberts",
            "Smith", "Taylor", "Thomas", "Walker", "White", "Williams", "Wilson", "Wright",
            "Adams", "Baker", "Carter", "Cook", "Cooper", "Edwards", "Green", "Hall",
            "Hughes", "Jones", "Martin", "Mitchell", "Moore", "Murphy", "Reed", "Rivera",
            "Rodriguez", "Sanchez", "Scott", "Stewart", "Turner", "Young", "Allen", "Bell",
            "Brooks", "Campbell", "Cox", "Flores", "Gonzalez", "Hill", "Howard", "Lopez"
        ]
        
        payment_methods = ["Credit Card", "PayPal", "Apple Pay", "Google Pay", "Debit Card"]
        
        # Generate customer data
        customers = []
        used_user_names = set()  # Track used user names to avoid duplicates
        
        # Set customer_key starting from 1105
        start_customer_key = 245
        
        for i in range(num_customers):
            # Generate unique buyer_user_name
            while True:
                # Create realistic user names (mix of patterns)
                user_patterns = [
                    lambda: f"{random.choice(first_names).lower()}{random.randint(10, 99)}",
                    lambda: f"{random.choice(last_names).lower()}{random.randint(1000, 9999)}",
                    lambda: f"{random.choice(first_names).lower()}.{random.choice(last_names).lower()}",
                    lambda: f"{random.choice(first_names).lower()}{random.choice(['_', '.', ''])}{random.choice(last_names).lower()}{random.randint(1, 99)}",
                    lambda: f"{random.choice(first_names).lower()}{random.choice(['x', 'z', 'q'])}{random.randint(10, 99)}"
                ]
                buyer_user_name = random.choice(user_patterns)()
                if buyer_user_name not in used_user_names:
                    used_user_names.add(buyer_user_name)
                    break
            
            # Generate personal information
            first_name = random.choice(first_names)
            last_name = random.choice(last_names)
            full_name = f"{first_name} {last_name}"
            
            # Get random geography data
            geography_row = geography_df.sample(n=1).iloc[0]
            
            # Generate address
            street_numbers = [random.randint(100, 9999), random.randint(100, 999)]
            street_names = [
                "Main St", "Oak Ave", "Pine Rd", "Cedar Ln", "Elm St", "Maple Dr",
                "First St", "Second Ave", "Park Rd", "Lake Dr", "Hill St", "Valley Rd",
                "Spring St", "Summer Ave", "Winter Dr", "Garden Ln", "Forest Rd",
                "River St", "Bridge Ave", "Sunset Dr", "Sunrise Ln", "Meadow Rd"
            ]
            
            street_1 = f"{random.choice(street_numbers)} {random.choice(street_names)}"
            
            # Sometimes add street_2 (apartment, suite, etc.)
            street_2 = None
            if random.random() > 0.7:  # 30% chance of having street_2
                apt_types = ["Apt", "Suite", "Unit", "#"]
                street_2 = f"{random.choice(apt_types)} {random.randint(1, 500)}"
            
            # Generate ship_date (random date within last 6 months)
            current_date = datetime.now()
            ship_date = current_date - timedelta(days=random.randint(1, 180))
            
            # Generate current timestamp
            current_time = datetime.now()
            effective_date = current_time
            expiry_date = current_time + timedelta(days=365*100)  # 100 years from now
            created_date = current_time
            updated_date = current_time
            
            # Create customer record
            customer = {
                'customer_key': start_customer_key + i,
                'buyer_user_name': buyer_user_name,
                'full_name': full_name,
                'first_name': first_name,
                'last_name': last_name,
                'country': geography_row['country_name'],
                'state': geography_row['state_name'],
                'city': geography_row['city_name'],
                'zipcode': geography_row['postal_code'],
                'payment_method': random.choice(payment_methods),
                'ship_date': ship_date,
                'street_1': street_1,
                'street_2': street_2,
                'ship_name': full_name,  # Usually same as full_name
                'effective_date': effective_date,
                'expiry_date': expiry_date,
                'is_current': True,
                'created_date': created_date,
                'updated_date': updated_date
            }
            
            customers.append(customer)
        
        # Create DataFrame
        df = pd.DataFrame(customers)
        
        logger.info(f"✅ Successfully generated {len(df)} new customer records")
        logger.info(f"Customer keys: {start_customer_key} to {start_customer_key + len(df) - 1}")
        logger.info(f"Countries generated: {df['country'].value_counts().head(5).to_dict()}")
        
        # Display first few rows for verification
        logger.info("First 3 generated customers:")
        for i, row in df.head(3).iterrows():
            logger.info(f"Customer {i+1}: customer_key={row['customer_key']}, buyer_user_name={row['buyer_user_name']}, full_name={row['full_name']}, country={row['country']}")
        
        return df
        
    except Exception as e:
        logger.error(f"❌ Failed to generate customer data: {e}")
        raise

def clean_dataframe_for_postgres(df: pd.DataFrame) -> pd.DataFrame:
    """Clean DataFrame for PostgreSQL insertion"""
    try:
        logger.info("Cleaning DataFrame for PostgreSQL insertion...")
        
        df_clean = df.copy()
        
        # Handle NaN values - convert to None for PostgreSQL
        df_clean = df_clean.where(pd.notnull(df_clean), None)
        
        # Convert datetime columns to proper format
        datetime_columns = ['ship_date', 'effective_date', 'expiry_date', 'created_date', 'updated_date']
        for col in datetime_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_datetime(df_clean[col], errors='coerce')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to datetime: {e}")
        
        # Handle boolean columns
        if 'is_current' in df_clean.columns:
            df_clean['is_current'] = df_clean['is_current'].astype(bool)
        
        # Handle numeric columns
        numeric_columns = ['customer_key']
        for col in numeric_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce').astype('Int64')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to numeric: {e}")
        
        # Handle string columns - ensure they're strings
        string_columns = ['buyer_user_name', 'full_name', 'first_name', 'last_name', 'country', 
                         'state', 'city', 'zipcode', 'payment_method', 'street_1', 'street_2', 'ship_name']
        
        for col in string_columns:
            if col in df_clean.columns:
                df_clean[col] = df_clean[col].astype(str)
                # Convert 'nan' strings back to None
                df_clean[col] = df_clean[col].replace('nan', None)
        
        logger.info("✅ DataFrame cleaned successfully")
        return df_clean
        
    except Exception as e:
        logger.error(f"❌ Failed to clean DataFrame: {e}")
        raise

def validate_data(df: pd.DataFrame) -> bool:
    """Validate data before insertion"""
    try:
        logger.info("Validating data...")
        
        # Check required columns
        required_columns = ['customer_key', 'buyer_user_name']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            logger.error(f"❌ Missing required columns: {missing_columns}")
            return False
        
        # Check for duplicate customer_keys within the new data
        if df['customer_key'].duplicated().any():
            logger.error("❌ Duplicate customer_key values found in new data")
            return False
        
        # Check for duplicate buyer_user_names within the new data
        if df['buyer_user_name'].duplicated().any():
            logger.error("❌ Duplicate buyer_user_name values found in new data")
            return False
        
        # Check that all customer_keys are unique within the new data
        unique_customer_keys = df['customer_key'].nunique()
        unique_user_names = df['buyer_user_name'].nunique()
        total_records = len(df)
        
        if unique_customer_keys != total_records:
            logger.error(f"❌ Customer Keys not unique: {unique_customer_keys} unique out of {total_records} records")
            return False
            
        if unique_user_names != total_records:
            logger.error(f"❌ Buyer User Names not unique: {unique_user_names} unique out of {total_records} records")
            return False
        
        # Check data types
        logger.info("Data validation passed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Data validation failed: {e}")
        return False

def check_existing_customer_keys(client: PostgreSQLClient, df: pd.DataFrame) -> bool:
    """Check if any customer_keys already exist in database"""
    try:
        logger.info("Checking for existing customer_keys in database...")
        
        # Get list of customer_keys from new data
        new_customer_keys = df['customer_key'].tolist()
        
        # Check if any of these customer_keys already exist in database
        with client.engine.connect() as conn:
            # Create a parameterized query to check for existing customer_keys
            placeholders = ','.join([':key' + str(i) for i in range(len(new_customer_keys))])
            query = f"SELECT customer_key FROM dim_customer WHERE customer_key IN ({placeholders})"
            
            params = {'key' + str(i): customer_key for i, customer_key in enumerate(new_customer_keys)}
            result = conn.execute(text(query), params)
            
            existing_keys = [row[0] for row in result.fetchall()]
        
        if existing_keys:
            logger.warning(f"⚠️ Found {len(existing_keys)} existing customer_keys: {existing_keys[:5]}...")
            logger.warning("⚠️ These records will be skipped to avoid duplicates")
            
            # Filter out existing customer_keys
            original_count = len(df)
            df.drop(df[df['customer_key'].isin(existing_keys)].index, inplace=True)
            filtered_count = len(df)
            
            logger.info(f"📊 Filtered data: {original_count} -> {filtered_count} records (removed {original_count - filtered_count} duplicates)")
            
            return filtered_count > 0
        else:
            logger.info("✅ No duplicate customer_keys found - all new data is unique")
            return True
            
    except Exception as e:
        logger.error(f"❌ Failed to check existing customer_keys: {e}")
        return True  # Continue with insertion if check fails

def insert_data_to_postgres(client: PostgreSQLClient, df: pd.DataFrame) -> bool:
    """Insert new data into PostgreSQL dim_customer table (append only)"""
    try:
        logger.info(f"Adding {len(df)} new rows to dim_customer table...")
        
        # Check if DataFrame is empty
        if df.empty:
            logger.warning("⚠️ DataFrame is empty, nothing to insert")
            return True
        
        # Display DataFrame info for debugging
        logger.info(f"DataFrame shape: {df.shape}")
        logger.info(f"DataFrame columns: {list(df.columns)}")
        logger.info(f"DataFrame dtypes:\n{df.dtypes}")
        
        # Check for any NaN values that might cause issues
        nan_counts = df.isnull().sum()
        if nan_counts.any():
            logger.warning(f"⚠️ Found NaN values: {nan_counts[nan_counts > 0].to_dict()}")
        
        # Check current row count before insertion
        initial_count = client.get_table_row_count('dim_customer')
        logger.info(f"📊 Current rows in dim_customer table: {initial_count}")
        
        # Insert new data using load_dataframe_to_table method from postgres_client
        logger.info("Inserting new data...")
        
        # Use the existing method from postgres_client
        success = client.load_dataframe_to_table(df, 'dim_customer', if_exists='append')
        
        if success:
            logger.info("✅ New data inserted successfully")
            
            # Verify insertion
            final_count = client.get_table_row_count('dim_customer')
            added_rows = final_count - initial_count
            logger.info(f"📊 Total rows in dim_customer table: {final_count} (+{added_rows} new rows)")
            
            return True
        else:
            logger.error("❌ Failed to insert data - load_dataframe_to_table returned False")
            return False
            
    except Exception as e:
        logger.error(f"❌ Failed to insert data: {e}")
        import traceback
        logger.error(f"❌ Full error: {traceback.format_exc()}")
        
        # Additional debugging info
        logger.error(f"❌ DataFrame info:")
        logger.error(f"   - Shape: {df.shape}")
        logger.error(f"   - Columns: {list(df.columns)}")
        logger.error(f"   - First row: {df.iloc[0].to_dict() if not df.empty else 'Empty DataFrame'}")
        
        return False

def main():
    """Main function"""
    try:
        logger.info("🚀 Starting dim_customer table generation...")
        
        # Generate new customer data
        num_customers = 500  # Generate 500 new customers
        df = generate_new_customer_data(num_customers)
        
        # Validate data
        if not validate_data(df):
            logger.error("❌ Data validation failed")
            return False
        
        # Clean data for PostgreSQL
        df_clean = clean_dataframe_for_postgres(df)
        
        # Initialize PostgreSQL client
        logger.info("Connecting to PostgreSQL...")
        client = PostgreSQLClient()
        
        if not client.connect():
            logger.error("❌ Failed to connect to PostgreSQL")
            return False
        
        # Check for existing customer_keys to avoid duplicates
        if not check_existing_customer_keys(client, df_clean):
            logger.warning("⚠️ No new data to insert (all customer_keys already exist)")
            client.disconnect()
            return True
        
        # Insert data
        if not insert_data_to_postgres(client, df_clean):
            logger.error("❌ Failed to insert data")
            return False
        
        # Get final summary
        logger.info("📋 Final Summary:")
        summary = client.get_database_summary()
        if 'dim_customer' in summary:
            logger.info(f"✅ dim_customer table: {summary['dim_customer']:,} rows")
        
        # Disconnect
        client.disconnect()
        
        logger.info("🎉 dim_customer table generation completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Script failed: {e}")
        import traceback
        logger.error(f"❌ Full error: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
