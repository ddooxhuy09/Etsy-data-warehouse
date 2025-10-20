"""
Generate dim_product table in PostgreSQL from CSV data
This script reads the dim_product.csv file and inserts it into the PostgreSQL dim_product table
"""

import pandas as pd
import logging
import sys
import os
from pathlib import Path
from datetime import datetime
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

def generate_new_product_data(num_products: int = 50) -> pd.DataFrame:
    """Generate new product data for dim_product table"""
    try:
        logger.info(f"Generating {num_products} new product records...")
        
        import random
        from datetime import datetime, timedelta
        
        # Product categories and types
        categories = [
            "Home & Garden", "Jewelry", "Clothing", "Art & Collectibles", 
            "Craft Supplies", "Electronics", "Books", "Health & Beauty"
        ]
        
        subcategories = {
            "Home & Garden": ["Decor", "Furniture", "Kitchen", "Garden Tools"],
            "Jewelry": ["Necklaces", "Rings", "Earrings", "Bracelets"],
            "Clothing": ["Tops", "Bottoms", "Dresses", "Accessories"],
            "Art & Collectibles": ["Paintings", "Sculptures", "Vintage", "Handmade"],
            "Craft Supplies": ["Fabric", "Tools", "Materials", "Patterns"],
            "Electronics": ["Gadgets", "Accessories", "Components", "DIY Kits"],
            "Books": ["Fiction", "Non-fiction", "Educational", "Vintage"],
            "Health & Beauty": ["Skincare", "Hair Care", "Bath", "Natural"]
        }
        
        product_types = ["Physical", "Digital", "Custom", "Vintage", "Handmade"]
        materials = ["Wood", "Metal", "Fabric", "Glass", "Ceramic", "Plastic", "Leather", "Paper"]
        colors = ["Red", "Blue", "Green", "Yellow", "Black", "White", "Brown", "Silver", "Gold"]
        
        # Generate product data
        products = []
        used_listing_ids = set()  # Track used listing IDs to avoid duplicates
        
        for i in range(num_products):
            # Generate unique listing_id (10-digit number)
            while True:
                listing_id = random.randint(1000000000, 9999999999)
                if listing_id not in used_listing_ids:
                    used_listing_ids.add(listing_id)
                    break
            
            # Select random category and subcategory
            category = random.choice(categories)
            subcategory = random.choice(subcategories[category])
            product_type = random.choice(product_types)
            
            # Generate title
            title_prefixes = ["Custom", "Handmade", "Vintage", "Premium", "Artisan", "Unique", "Beautiful"]
            title_suffixes = ["Gift", "Item", "Product", "Creation", "Masterpiece", "Treasure"]
            title = f"{random.choice(title_prefixes)} {category} {subcategory} {random.choice(title_suffixes)}"
            
            # Generate description
            description = f"A beautiful {product_type.lower()} {subcategory.lower()} perfect for {category.lower()} enthusiasts. Made with care and attention to detail."
            
            # Generate price (between $5 and $500)
            price = round(random.uniform(5.0, 500.0), 2)
            
            # Generate other attributes
            quantity = random.randint(1, 100)
            material = random.choice(materials)
            color = random.choice(colors)
            
            # Generate tags and materials as JSON strings
            num_tags = random.randint(3, 8)
            tags = [f"tag_{j}" for j in range(num_tags)]
            tags_list = json.dumps(tags)
            
            num_materials = random.randint(1, 3)
            materials_list = [random.choice(materials) for _ in range(num_materials)]
            materials_list = json.dumps(list(set(materials_list)))  # Remove duplicates
            
            # Generate SKU with letter prefix (like CF622073073)
            sku_prefixes = ["CF", "MG", "NL", "PZ", "DT", "MH", "FT", "LM", "TD", "SN", "DS"]
            prefix = random.choice(sku_prefixes)
            sku_number = random.randint(100000, 999999)
            sku = f"{prefix}{sku_number}"
            sku_list = json.dumps([sku])
            
            # Generate variation data
            variation_1_type = random.choice(["Size", "Color", "Style", "Material"]) if random.random() > 0.5 else None
            variation_1_name = f"{variation_1_type.lower()}_option" if variation_1_type else None
            variation_1_values = json.dumps([f"option_{j}" for j in range(random.randint(2, 4))]) if variation_1_type else None
            
            # Generate dimensions
            dimensions = f"{random.randint(1, 50)}x{random.randint(1, 50)}x{random.randint(1, 20)} inches"
            
            # Generate story
            story = f"This {subcategory.lower()} was created with passion and dedication. Each piece is carefully crafted to bring joy to your {category.lower()} space."
            
            # Generate current timestamp
            current_time = datetime.now()
            effective_date = current_time
            expiry_date = current_time + timedelta(days=365*100)  # 100 years from now
            created_date = current_time
            updated_date = current_time
            
            # Create product record
            product = {
                'listing_id': listing_id,
                'title': title,
                'description': description,
                'price': price,
                'currency_code': 'USD',
                'quantity': quantity,
                'category': category,
                'subcategory': subcategory,
                'product_type': product_type,
                'materials_list': materials_list,
                'tags_list': tags_list,
                'color': color,
                'material': material,
                'dimensions': dimensions,
                'how_made': f"Handcrafted {product_type.lower()} technique",
                'variation_1_type': variation_1_type,
                'variation_1_name': variation_1_name,
                'variation_1_values': variation_1_values,
                'variation_2_type': None,
                'variation_2_name': None,
                'variation_2_values': None,
                'image_urls': '[]',
                'primary_image_url': f"https://example.com/images/product_{listing_id}.jpg",
                'sku_list': sku_list,
                'story': story,
                'instructions': f"Care instructions for {subcategory.lower()}",
                'how_use': f"Perfect for {category.lower()} applications",
                'fit_for': f"Suitable for {category.lower()} enthusiasts",
                'country_origin': random.choice(["USA", "Canada", "Mexico", "UK", "Germany", "France"]),
                'completeness_score': round(random.uniform(0.7, 1.0), 2),
                'effective_date': effective_date,
                'expiry_date': expiry_date,
                'is_current': True,
                'created_date': created_date,
                'updated_date': updated_date
            }
            
            products.append(product)
        
        # Create DataFrame
        df = pd.DataFrame(products)
        
        # Set product_key starting from 34
        # Get the next available product_key from database or start from 34
        start_product_key = 134
        
        # Generate product_key for each row
        df['product_key'] = range(start_product_key, start_product_key + len(df))
        logger.info(f"Set product_key starting from {start_product_key} to {start_product_key + len(df) - 1}")
        
        logger.info(f"✅ Successfully generated {len(df)} new product records")
        logger.info(f"Categories generated: {df['category'].value_counts().to_dict()}")
        
        # Display first few rows for verification
        logger.info("First 3 generated products:")
        for i, row in df.head(3).iterrows():
            logger.info(f"Product {i+1}: listing_id={row['listing_id']}, title={row['title'][:50]}..., price=${row['price']}")
        
        return df
        
    except Exception as e:
        logger.error(f"❌ Failed to generate product data: {e}")
        raise

def read_dim_product_csv(csv_path: str) -> pd.DataFrame:
    """Read dim_product.csv file (alternative method)"""
    try:
        logger.info(f"Reading dim_product CSV from: {csv_path}")
        
        # Read CSV file
        df = pd.read_csv(csv_path)
        
        logger.info(f"✅ Successfully read {len(df)} rows from dim_product.csv")
        logger.info(f"Columns: {list(df.columns)}")
        
        # Display first few rows for verification
        logger.info("First 3 rows:")
        for i, row in df.head(3).iterrows():
            logger.info(f"Row {i+1}: product_key={row.get('product_key')}, listing_id={row.get('listing_id')}, title={str(row.get('title', ''))[:50]}...")
        
        return df
        
    except Exception as e:
        logger.error(f"❌ Failed to read CSV file: {e}")
        raise

def clean_dataframe_for_postgres(df: pd.DataFrame) -> pd.DataFrame:
    """Clean DataFrame for PostgreSQL insertion"""
    try:
        logger.info("Cleaning DataFrame for PostgreSQL insertion...")
        
        df_clean = df.copy()
        
        # Handle NaN values - convert to None for PostgreSQL
        df_clean = df_clean.where(pd.notnull(df_clean), None)
        
        # Convert datetime columns to proper format
        datetime_columns = ['effective_date', 'expiry_date', 'created_date', 'updated_date']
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
        numeric_columns = ['product_key', 'listing_id', 'price', 'quantity', 'completeness_score']
        for col in numeric_columns:
            if col in df_clean.columns:
                try:
                    if col == 'product_key' or col == 'listing_id':
                        df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce').astype('Int64')
                    elif col in ['price', 'completeness_score']:
                        df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce')
                    elif col == 'quantity':
                        df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce').astype('Int64')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to numeric: {e}")
        
        # Handle string columns - ensure they're strings
        string_columns = ['title', 'description', 'currency_code', 'category', 'subcategory', 
                         'product_type', 'materials_list', 'tags_list', 'color', 'material', 
                         'dimensions', 'how_made', 'variation_1_type', 'variation_1_name', 
                         'variation_1_values', 'variation_2_type', 'variation_2_name', 
                         'variation_2_values', 'image_urls', 'primary_image_url', 'sku_list', 
                         'story', 'instructions', 'how_use', 'fit_for', 'country_origin']
        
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
        required_columns = ['product_key', 'listing_id', 'title']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            logger.error(f"❌ Missing required columns: {missing_columns}")
            return False
        
        # Check for duplicate product_keys within the new data
        if df['product_key'].duplicated().any():
            logger.error("❌ Duplicate product_key values found in new data")
            return False
        
        # Check for duplicate listing_ids within the new data
        if df['listing_id'].duplicated().any():
            logger.error("❌ Duplicate listing_id values found in new data")
            return False
        
        # Check that all product_keys are unique within the new data
        unique_product_keys = df['product_key'].nunique()
        unique_listing_ids = df['listing_id'].nunique()
        total_records = len(df)
        
        if unique_product_keys != total_records:
            logger.error(f"❌ Product Keys not unique: {unique_product_keys} unique out of {total_records} records")
            return False
            
        if unique_listing_ids != total_records:
            logger.error(f"❌ Listing IDs not unique: {unique_listing_ids} unique out of {total_records} records")
            return False
        
        # Check data types
        logger.info("Data validation passed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Data validation failed: {e}")
        return False

def check_existing_listing_ids(client: PostgreSQLClient, df: pd.DataFrame) -> bool:
    """Check if any listing_ids already exist in database"""
    try:
        logger.info("Checking for existing listing_ids in database...")
        
        # Get list of listing_ids from new data
        new_listing_ids = df['listing_id'].tolist()
        
        # Check if any of these listing_ids already exist in database
        with client.engine.connect() as conn:
            # Create a parameterized query to check for existing listing_ids
            placeholders = ','.join([':id' + str(i) for i in range(len(new_listing_ids))])
            query = f"SELECT listing_id FROM dim_product WHERE listing_id IN ({placeholders})"
            
            params = {'id' + str(i): listing_id for i, listing_id in enumerate(new_listing_ids)}
            result = conn.execute(text(query), params)
            
            existing_ids = [row[0] for row in result.fetchall()]
        
        if existing_ids:
            logger.warning(f"⚠️ Found {len(existing_ids)} existing listing_ids: {existing_ids[:5]}...")
            logger.warning("⚠️ These records will be skipped to avoid duplicates")
            
            # Filter out existing listing_ids
            original_count = len(df)
            df.drop(df[df['listing_id'].isin(existing_ids)].index, inplace=True)
            filtered_count = len(df)
            
            logger.info(f"📊 Filtered data: {original_count} -> {filtered_count} records (removed {original_count - filtered_count} duplicates)")
            
            return filtered_count > 0
        else:
            logger.info("✅ No duplicate listing_ids found - all new data is unique")
            return True
            
    except Exception as e:
        logger.error(f"❌ Failed to check existing listing_ids: {e}")
        return True  # Continue with insertion if check fails


def insert_data_to_postgres(client: PostgreSQLClient, df: pd.DataFrame) -> bool:
    """Insert new data into PostgreSQL dim_product table (append only)"""
    try:
        logger.info(f"Adding {len(df)} new rows to dim_product table...")
        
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
        initial_count = client.get_table_row_count('dim_product')
        logger.info(f"📊 Current rows in dim_product table: {initial_count}")
        
        # Insert new data using load_dataframe_to_table method from postgres_client
        logger.info("Inserting new data...")
        
        # Use the existing method from postgres_client
        success = client.load_dataframe_to_table(df, 'dim_product', if_exists='append')
        
        if success:
            logger.info("✅ New data inserted successfully")
            
            # Verify insertion
            final_count = client.get_table_row_count('dim_product')
            added_rows = final_count - initial_count
            logger.info(f"📊 Total rows in dim_product table: {final_count} (+{added_rows} new rows)")
            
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
        logger.info("🚀 Starting dim_product table generation...")
        
        # Generate new product data
        num_products = 50  # You can change this number
        df = generate_new_product_data(num_products)
        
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
        
        # Check for existing listing_ids to avoid duplicates
        if not check_existing_listing_ids(client, df_clean):
            logger.warning("⚠️ No new data to insert (all listing_ids already exist)")
            client.disconnect()
            return True
        
        # Insert data
        if not insert_data_to_postgres(client, df_clean):
            logger.error("❌ Failed to insert data")
            return False
        
        # Get final summary
        logger.info("📋 Final Summary:")
        summary = client.get_database_summary()
        if 'dim_product' in summary:
            logger.info(f"✅ dim_product table: {summary['dim_product']:,} rows")
        
        # Disconnect
        client.disconnect()
        
        logger.info("🎉 dim_product table generation completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Script failed: {e}")
        import traceback
        logger.error(f"❌ Full error: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
