import pandas as pd
import logging
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
import random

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

def generate_bank_account_data(num_accounts: int = 150) -> pd.DataFrame:
    """Generate bank account data for dim_bank_account table"""
    try:
        logger.info(f"Generating {num_accounts} bank account records...")
        
        # Vietnamese names for realistic bank accounts (expanded list)
        vietnamese_names = [
            "NGUYEN HOANG TRAM ANH", "TRAN THI MINH CHAU", "LE VAN DUC", "PHAM THI HOA",
            "HOANG VAN KHANH", "VU THI LAN", "NGUYEN VAN MINH", "TRAN THI NGOC",
            "LE VAN PHUC", "PHAM THI QUYNH", "HOANG VAN SON", "VU THI TU",
            "NGUYEN VAN UYEN", "TRAN THI VY", "LE VAN XUAN", "PHAM THI YEN",
            "HOANG VAN ANH", "VU THI BINH", "NGUYEN VAN CUONG", "TRAN THI DUNG",
            "LE THI EM", "PHAM VAN GIANG", "HOANG THI HOA", "VU VAN HUY",
            "NGUYEN THI KIM", "TRAN VAN LINH", "LE THI MAI", "PHAM VAN NAM",
            "HOANG THI OANH", "VU VAN PHONG", "NGUYEN THI QUYEN", "TRAN VAN RANG",
            "LE THI SANG", "PHAM VAN TAN", "HOANG THI UYEN", "VU VAN VIET",
            "NGUYEN THI XUAN", "TRAN VAN YEN", "LE THI ZUNG", "PHAM VAN AN",
            "HOANG THI BINH", "VU VAN CUONG", "NGUYEN THI DUYEN", "TRAN VAN EM",
            "LE THI GIANG", "PHAM VAN HOA", "HOANG THI INH", "VU VAN KIM",
            "NGUYEN THI LINH", "TRAN VAN MAI", "LE THI NAM", "PHAM VAN OANH",
            "HOANG THI PHONG", "VU VAN QUYEN", "NGUYEN THI RANG", "TRAN VAN SANG",
            "LE THI TAN", "PHAM VAN UYEN", "HOANG THI VIET", "VU VAN XUAN",
            "NGUYEN THI YEN", "TRAN VAN ZUNG", "LE THI AN", "PHAM VAN BINH",
            "HOANG THI CUONG", "VU VAN DUYEN", "NGUYEN THI EM", "TRAN VAN GIANG",
            "LE THI HOA", "PHAM VAN INH", "HOANG THI KIM", "VU VAN LINH",
            "NGUYEN THI MAI", "TRAN VAN NAM", "LE THI OANH", "PHAM VAN PHONG",
            "HOANG THI QUYEN", "VU VAN RANG", "NGUYEN THI SANG", "TRAN VAN TAN",
            "LE THI UYEN", "PHAM VAN VIET", "HOANG THI XUAN", "VU VAN YEN",
            "NGUYEN THI ZUNG", "TRAN VAN AN", "LE THI BINH", "PHAM VAN CUONG",
            "HOANG THI DUYEN", "VU VAN EM", "NGUYEN THI GIANG", "TRAN VAN HOA",
            "LE THI INH", "PHAM VAN KIM", "HOANG THI LINH", "VU VAN MAI",
            "NGUYEN THI NAM", "TRAN VAN OANH", "LE THI PHONG", "PHAM VAN QUYEN",
            "HOANG THI RANG", "VU VAN SANG", "NGUYEN THI TAN", "TRAN VAN UYEN",
            "LE THI VIET", "PHAM VAN XUAN", "HOANG THI YEN", "VU VAN ZUNG",
            "NGUYEN THI AN", "TRAN VAN BINH", "LE THI CUONG", "PHAM VAN DUYEN",
            "HOANG THI EM", "VU VAN GIANG", "NGUYEN THI HOA", "TRAN VAN INH",
            "LE THI KIM", "PHAM VAN LINH", "HOANG THI MAI", "VU VAN NAM",
            "NGUYEN THI OANH", "TRAN VAN PHONG", "LE THI QUYEN", "PHAM VAN RANG",
            "HOANG THI SANG", "VU VAN TAN", "NGUYEN THI UYEN", "TRAN VAN VIET",
            "LE THI XUAN", "PHAM VAN YEN", "HOANG THI ZUNG", "VU VAN AN",
            "NGUYEN THI BINH", "TRAN VAN CUONG", "LE THI DUYEN", "PHAM VAN EM"
        ]
        
        # Vietnamese addresses (expanded list)
        vietnamese_addresses = [
            "Tổ 7, Khu Phố Tân Phú, Phú Mỹ, Phú Mỹ, Bà Rịa - Vũng Tàu, Vietnam",
            "Số 123, Đường Lê Lợi, Phường Bến Nghé, Quận 1, TP.HCM, Vietnam",
            "Tổ 5, Khu Phố 2, Phường An Phú, Quận 2, TP.HCM, Vietnam",
            "Số 456, Đường Nguyễn Huệ, Phường Bến Nghé, Quận 1, TP.HCM, Vietnam",
            "Tổ 12, Khu Phố 3, Phường Thủ Đức, TP.Thủ Đức, TP.HCM, Vietnam",
            "Số 789, Đường Điện Biên Phủ, Phường 15, Quận Bình Thạnh, TP.HCM, Vietnam",
            "Tổ 8, Khu Phố 4, Phường Tân Bình, Quận Tân Bình, TP.HCM, Vietnam",
            "Số 321, Đường Cách Mạng Tháng 8, Phường 10, Quận 3, TP.HCM, Vietnam",
            "Tổ 15, Khu Phố 6, Phường Tân Phú, Quận 7, TP.HCM, Vietnam",
            "Số 654, Đường Võ Văn Tần, Phường 6, Quận 3, TP.HCM, Vietnam",
            "Số 987, Đường Trần Hưng Đạo, Phường 5, Quận 5, TP.HCM, Vietnam",
            "Tổ 3, Khu Phố 1, Phường 14, Quận 10, TP.HCM, Vietnam",
            "Số 147, Đường Lý Tự Trọng, Phường Bến Nghé, Quận 1, TP.HCM, Vietnam",
            "Tổ 9, Khu Phố 5, Phường 25, Quận Bình Thạnh, TP.HCM, Vietnam",
            "Số 258, Đường Hai Bà Trưng, Phường 6, Quận 3, TP.HCM, Vietnam",
            "Tổ 11, Khu Phố 7, Phường Tân Phong, Quận 7, TP.HCM, Vietnam",
            "Số 369, Đường Nguyễn Thị Minh Khai, Phường 6, Quận 3, TP.HCM, Vietnam",
            "Tổ 13, Khu Phố 8, Phường An Khánh, Quận 2, TP.HCM, Vietnam",
            "Số 741, Đường Pasteur, Phường 6, Quận 3, TP.HCM, Vietnam",
            "Tổ 16, Khu Phố 9, Phường Tân Thuận Đông, Quận 7, TP.HCM, Vietnam",
            "Số 852, Đường Nam Kỳ Khởi Nghĩa, Phường 8, Quận 3, TP.HCM, Vietnam",
            "Tổ 18, Khu Phố 10, Phường Thảo Điền, Quận 2, TP.HCM, Vietnam",
            "Số 963, Đường Lê Văn Việt, Phường Hiệp Phú, Quận 9, TP.HCM, Vietnam",
            "Tổ 20, Khu Phố 11, Phường Tân Chánh Hiệp, Quận 12, TP.HCM, Vietnam",
            "Số 159, Đường Quang Trung, Phường 14, Quận Gò Vấp, TP.HCM, Vietnam",
            "Tổ 22, Khu Phố 12, Phường 3, Quận Bình Thạnh, TP.HCM, Vietnam",
            "Số 357, Đường Nguyễn Văn Cừ, Phường 4, Quận 5, TP.HCM, Vietnam",
            "Tổ 24, Khu Phố 13, Phường 2, Quận Tân Bình, TP.HCM, Vietnam",
            "Số 468, Đường Hùng Vương, Phường 4, Quận 5, TP.HCM, Vietnam",
            "Tổ 26, Khu Phố 14, Phường 1, Quận 11, TP.HCM, Vietnam",
            "Số 579, Đường Lê Hồng Phong, Phường 2, Quận 5, TP.HCM, Vietnam",
            "Tổ 28, Khu Phố 15, Phường 3, Quận 10, TP.HCM, Vietnam",
            "Số 680, Đường Trần Phú, Phường 4, Quận 5, TP.HCM, Vietnam",
            "Tổ 30, Khu Phố 16, Phường 5, Quận 6, TP.HCM, Vietnam",
            "Số 791, Đường Ngô Gia Tự, Phường 2, Quận 10, TP.HCM, Vietnam",
            "Tổ 32, Khu Phố 17, Phường 6, Quận 8, TP.HCM, Vietnam",
            "Số 802, Đường Hồng Bàng, Phường 12, Quận 5, TP.HCM, Vietnam",
            "Tổ 34, Khu Phố 18, Phường 7, Quận 4, TP.HCM, Vietnam",
            "Số 913, Đường Vĩnh Viễn, Phường 3, Quận 10, TP.HCM, Vietnam",
            "Tổ 36, Khu Phố 19, Phường 8, Quận 6, TP.HCM, Vietnam",
            "Số 024, Đường Bạch Đằng, Phường 2, Quận Tân Bình, TP.HCM, Vietnam",
            "Tổ 38, Khu Phố 20, Phường 9, Quận 8, TP.HCM, Vietnam",
            "Số 135, Đường Cộng Hòa, Phường 4, Quận Tân Bình, TP.HCM, Vietnam",
            "Tổ 40, Khu Phố 21, Phường 10, Quận 12, TP.HCM, Vietnam",
            "Số 246, Đường Hoàng Hoa Thám, Phường 13, Quận Tân Bình, TP.HCM, Vietnam",
            "Tổ 42, Khu Phố 22, Phường 11, Quận 11, TP.HCM, Vietnam",
            "Số 357, Đường Lạc Long Quân, Phường 1, Quận 11, TP.HCM, Vietnam",
            "Tổ 44, Khu Phố 23, Phường 12, Quận 6, TP.HCM, Vietnam",
            "Số 468, Đường Bình Lợi, Phường 13, Quận Bình Thạnh, TP.HCM, Vietnam",
            "Tổ 46, Khu Phố 24, Phường 14, Quận 8, TP.HCM, Vietnam",
            "Số 579, Đường Lê Đức Thọ, Phường 15, Quận Gò Vấp, TP.HCM, Vietnam",
            "Tổ 48, Khu Phố 25, Phường 16, Quận 8, TP.HCM, Vietnam",
            "Số 680, Đường Nguyễn Oanh, Phường 17, Quận Gò Vấp, TP.HCM, Vietnam",
            "Tổ 50, Khu Phố 26, Phường 18, Quận 12, TP.HCM, Vietnam",
            "Số 791, Đường Phan Văn Trị, Phường 1, Quận Gò Vấp, TP.HCM, Vietnam",
            "Tổ 52, Khu Phố 27, Phường 2, Quận 12, TP.HCM, Vietnam",
            "Số 802, Đường Quang Trung, Phường 3, Quận Gò Vấp, TP.HCM, Vietnam",
            "Tổ 54, Khu Phố 28, Phường 4, Quận 12, TP.HCM, Vietnam",
            "Số 913, Đường Nguyễn Kiệm, Phường 3, Quận Gò Vấp, TP.HCM, Vietnam",
            "Tổ 56, Khu Phố 29, Phường 5, Quận 12, TP.HCM, Vietnam",
            "Số 024, Đường Phạm Văn Đồng, Phường 1, Quận Thủ Đức, TP.HCM, Vietnam",
            "Tổ 58, Khu Phố 30, Phường 6, Quận 9, TP.HCM, Vietnam",
            "Số 135, Đường Kha Vạn Cân, Phường Hiệp Bình Chánh, Quận Thủ Đức, TP.HCM, Vietnam",
            "Tổ 60, Khu Phố 31, Phường 7, Quận 9, TP.HCM, Vietnam",
            "Số 246, Đường Võ Văn Ngân, Phường Linh Chiểu, Quận Thủ Đức, TP.HCM, Vietnam",
            "Tổ 62, Khu Phố 32, Phường 8, Quận 9, TP.HCM, Vietnam",
            "Số 357, Đường Đặng Văn Bi, Phường Bình Thọ, Quận Thủ Đức, TP.HCM, Vietnam",
            "Tổ 64, Khu Phố 33, Phường 9, Quận 9, TP.HCM, Vietnam",
            "Số 468, Đường Tô Ngọc Vân, Phường Linh Tây, Quận Thủ Đức, TP.HCM, Vietnam",
            "Tổ 66, Khu Phố 34, Phường 10, Quận 9, TP.HCM, Vietnam",
            "Số 579, Đường Nguyễn Văn Bá, Phường Hiệp Phú, Quận 9, TP.HCM, Vietnam",
            "Tổ 68, Khu Phố 35, Phường 11, Quận 9, TP.HCM, Vietnam",
            "Số 680, Đường Tân Sơn Nhì, Phường Tân Sơn Nhì, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 70, Khu Phố 36, Phường 12, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 791, Đường Tân Hương, Phường Tân Quý, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 72, Khu Phố 37, Phường 13, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 802, Đường Tân Kỳ Tân Quý, Phường Tân Thành, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 74, Khu Phố 38, Phường 14, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 913, Đường Tân Sơn, Phường Tân Thới Hòa, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 76, Khu Phố 39, Phường 15, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 024, Đường Lê Trọng Tấn, Phường Sơn Kỳ, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 78, Khu Phố 40, Phường 16, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 135, Đường Tân Kỳ Tân Quý, Phường Tân Thành, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 80, Khu Phố 41, Phường 17, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 246, Đường Tân Sơn Nhì, Phường Tân Sơn Nhì, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 82, Khu Phố 42, Phường 18, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 357, Đường Tân Hương, Phường Tân Quý, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 84, Khu Phố 43, Phường 19, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 468, Đường Tân Kỳ Tân Quý, Phường Tân Thành, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 86, Khu Phố 44, Phường 20, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 579, Đường Tân Sơn, Phường Tân Thới Hòa, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 88, Khu Phố 45, Phường 21, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 680, Đường Lê Trọng Tấn, Phường Sơn Kỳ, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 90, Khu Phố 46, Phường 22, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 791, Đường Tân Kỳ Tân Quý, Phường Tân Thành, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 92, Khu Phố 47, Phường 23, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 802, Đường Tân Sơn Nhì, Phường Tân Sơn Nhì, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 94, Khu Phố 48, Phường 24, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 913, Đường Tân Hương, Phường Tân Quý, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 96, Khu Phố 49, Phường 25, Quận Tân Phú, TP.HCM, Vietnam",
            "Số 024, Đường Tân Kỳ Tân Quý, Phường Tân Thành, Quận Tân Phú, TP.HCM, Vietnam",
            "Tổ 98, Khu Phố 50, Phường 26, Quận Tân Phú, TP.HCM, Vietnam"
        ]
        
        # Generate bank accounts
        bank_accounts = []
        start_bank_account_key = 1
        
        # First account is the sample account from the SQL
        sample_account = {
            'bank_account_key': start_bank_account_key,
            'account_number': '8007041138769',
            'account_name': 'NGUYEN HOANG TRAM ANH',
            'opening_date': pd.to_datetime('2020-09-05'),
            'cif_number': '00402845',
            'customer_address': 'Tổ 7, Khu Phố Tân Phú, Phú Mỹ, Phú Mỹ, Bà Rịa - Vũng Tàu, Vietnam',
            'is_active': True,
            'currency_code': 'VND',
            'created_date': datetime.now(),
            'updated_date': datetime.now()
        }
        bank_accounts.append(sample_account)
        
        # Generate additional accounts
        for i in range(1, num_accounts):
            # Generate account number (12-15 digits) - more diverse range
            account_number = str(random.randint(100000000000, 999999999999))
            
            # Select random name and address
            account_name = random.choice(vietnamese_names)
            customer_address = random.choice(vietnamese_addresses)
            
            # Generate CIF number (8 digits) - more diverse
            cif_number = f"{random.randint(1000000, 99999999):08d}"
            
            # Generate opening date (random date from 2015 to 2023)
            start_date = datetime(2015, 1, 1)
            end_date = datetime(2023, 12, 31)
            opening_date = start_date + timedelta(days=random.randint(0, (end_date - start_date).days))
            
            # Account status (95% active)
            is_active = random.random() > 0.05
            
            # Current timestamp
            current_time = datetime.now()
            
            bank_account = {
                'bank_account_key': start_bank_account_key + i,
                'account_number': account_number,
                'account_name': account_name,
                'opening_date': opening_date,
                'cif_number': cif_number,
                'customer_address': customer_address,
                'is_active': is_active,
                'currency_code': 'VND',
                'created_date': current_time,
                'updated_date': current_time
            }
            
            bank_accounts.append(bank_account)
        
        # Create DataFrame
        df = pd.DataFrame(bank_accounts)
        
        logger.info(f"✅ Successfully generated {len(df)} bank account records")
        logger.info(f"Bank account keys: {start_bank_account_key} to {start_bank_account_key + len(df) - 1}")
        logger.info(f"Active accounts: {df['is_active'].sum()}")
        logger.info(f"Inactive accounts: {(~df['is_active']).sum()}")
        
        # Display sample rows for verification (first 3 and last 3)
        logger.info("Sample generated bank accounts (first 3):")
        for i, row in df.head(3).iterrows():
            logger.info(f"Account {i+1}: account_number={row['account_number']}, account_name={row['account_name']}, is_active={row['is_active']}")
        
        logger.info("Sample generated bank accounts (last 3):")
        for i, row in df.tail(3).iterrows():
            logger.info(f"Account {i+1}: account_number={row['account_number']}, account_name={row['account_name']}, is_active={row['is_active']}")
        
        return df
        
    except Exception as e:
        logger.error(f"❌ Failed to generate bank account data: {e}")
        raise

def clean_dataframe_for_postgres(df: pd.DataFrame) -> pd.DataFrame:
    """Clean DataFrame for PostgreSQL insertion"""
    try:
        logger.info("Cleaning DataFrame for PostgreSQL insertion...")
        
        df_clean = df.copy()
        
        # Handle NaN values - convert to None for PostgreSQL
        df_clean = df_clean.where(pd.notnull(df_clean), None)
        
        # Convert datetime columns to proper format
        datetime_columns = ['opening_date', 'created_date', 'updated_date']
        for col in datetime_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_datetime(df_clean[col], errors='coerce')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to datetime: {e}")
        
        # Handle boolean columns
        if 'is_active' in df_clean.columns:
            df_clean['is_active'] = df_clean['is_active'].astype(bool)
        
        # Handle numeric columns
        numeric_columns = ['bank_account_key']
        for col in numeric_columns:
            if col in df_clean.columns:
                try:
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce').astype('Int64')
                except Exception as e:
                    logger.warning(f"Could not convert {col} to numeric: {e}")
        
        # Handle string columns - ensure they're strings
        string_columns = ['account_number', 'account_name', 'cif_number', 'customer_address', 'currency_code']
        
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
        required_columns = ['bank_account_key', 'account_number', 'account_name']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            logger.error(f"❌ Missing required columns: {missing_columns}")
            return False
        
        # Check for duplicate bank_account_keys within the new data
        if df['bank_account_key'].duplicated().any():
            logger.error("❌ Duplicate bank_account_key values found in new data")
            return False
        
        # Check for duplicate account_numbers within the new data
        if df['account_number'].duplicated().any():
            logger.error("❌ Duplicate account_number values found in new data")
            return False
        
        # Check that all bank_account_keys are unique within the new data
        unique_bank_account_keys = df['bank_account_key'].nunique()
        unique_account_numbers = df['account_number'].nunique()
        total_records = len(df)
        
        if unique_bank_account_keys != total_records:
            logger.error(f"❌ Bank Account Keys not unique: {unique_bank_account_keys} unique out of {total_records} records")
            return False
            
        if unique_account_numbers != total_records:
            logger.error(f"❌ Account Numbers not unique: {unique_account_numbers} unique out of {total_records} records")
            return False
        
        # Check data types
        logger.info("Data validation passed")
        return True
        
    except Exception as e:
        logger.error(f"❌ Data validation failed: {e}")
        return False

def check_existing_bank_account_keys(client: PostgreSQLClient, df: pd.DataFrame) -> bool:
    """Check if any bank_account_keys already exist in database"""
    try:
        logger.info("Checking for existing bank_account_keys in database...")
        
        # Get list of bank_account_keys from new data
        new_bank_account_keys = df['bank_account_key'].tolist()
        
        # Check if any of these bank_account_keys already exist in database
        with client.engine.connect() as conn:
            # Create a parameterized query to check for existing bank_account_keys
            placeholders = ','.join([':key' + str(i) for i in range(len(new_bank_account_keys))])
            query = f"SELECT bank_account_key FROM dim_bank_account WHERE bank_account_key IN ({placeholders})"
            
            params = {'key' + str(i): bank_account_key for i, bank_account_key in enumerate(new_bank_account_keys)}
            result = conn.execute(text(query), params)
            
            existing_keys = [row[0] for row in result.fetchall()]
        
        if existing_keys:
            logger.warning(f"⚠️ Found {len(existing_keys)} existing bank_account_keys: {existing_keys[:5]}...")
            logger.warning("⚠️ These records will be skipped to avoid duplicates")
            
            # Filter out existing bank_account_keys
            original_count = len(df)
            df.drop(df[df['bank_account_key'].isin(existing_keys)].index, inplace=True)
            filtered_count = len(df)
            
            logger.info(f"📊 Filtered data: {original_count} -> {filtered_count} records (removed {original_count - filtered_count} duplicates)")
            
            return filtered_count > 0
        else:
            logger.info("✅ No duplicate bank_account_keys found - all new data is unique")
            return True
            
    except Exception as e:
        logger.error(f"❌ Failed to check existing bank_account_keys: {e}")
        return True  # Continue with insertion if check fails

def insert_data_to_postgres(client: PostgreSQLClient, df: pd.DataFrame) -> bool:
    """Insert new data into PostgreSQL dim_bank_account table (append only)"""
    try:
        logger.info(f"Adding {len(df)} new rows to dim_bank_account table...")
        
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
        initial_count = client.get_table_row_count('dim_bank_account')
        logger.info(f"📊 Current rows in dim_bank_account table: {initial_count}")
        
        # Insert new data using load_dataframe_to_table method from postgres_client
        logger.info("Inserting new data...")
        
        # Use the existing method from postgres_client
        success = client.load_dataframe_to_table(df, 'dim_bank_account', if_exists='append')
        
        if success:
            logger.info("✅ New data inserted successfully")
            
            # Verify insertion
            final_count = client.get_table_row_count('dim_bank_account')
            added_rows = final_count - initial_count
            logger.info(f"📊 Total rows in dim_bank_account table: {final_count} (+{added_rows} new rows)")
            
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
        logger.info("🚀 Starting dim_bank_account table generation...")
        
        # Generate new bank account data
        num_accounts = 150  # Generate 150 bank accounts including the sample one
        df = generate_bank_account_data(num_accounts)
        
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
        
        # Check for existing bank_account_keys to avoid duplicates
        if not check_existing_bank_account_keys(client, df_clean):
            logger.warning("⚠️ No new data to insert (all bank_account_keys already exist)")
            client.disconnect()
            return True
        
        # Insert data
        if not insert_data_to_postgres(client, df_clean):
            logger.error("❌ Failed to insert data")
            return False
        
        # Get final summary
        logger.info("📋 Final Summary:")
        summary = client.get_database_summary()
        if 'dim_bank_account' in summary:
            logger.info(f"✅ dim_bank_account table: {summary['dim_bank_account']:,} rows")
        
        # Disconnect
        client.disconnect()
        
        logger.info("🎉 dim_bank_account table generation completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Script failed: {e}")
        import traceback
        logger.error(f"❌ Full error: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)