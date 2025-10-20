"""
Configuration for Etsy Data Processing - MinIO Pipeline
"""

import os
from datetime import datetime, timedelta
from typing import Dict, List

# Dynamic period configuration based on raw data folders
def get_available_raw_periods() -> List[str]:
    """Scan data/raw/ folder to get available periods"""
    from pathlib import Path
    
    raw_path = Path("data/raw")
    available_periods = []
    
    if raw_path.exists():
        for item in raw_path.iterdir():
            if item.is_dir():
                folder_name = item.name
                # Validate period format (YYYY-MM)
                if _is_valid_period_format(folder_name):
                    available_periods.append(folder_name)
    
    # Sort periods chronologically
    available_periods.sort()
    return available_periods

def get_latest_available_period() -> str:
    """Get the latest period available in raw data folders"""
    available_periods = get_available_raw_periods()
    if available_periods:
        return available_periods[-1]  # Latest period
    else:
        # Fallback to current month if no raw data
        return datetime.now().strftime("%Y-%m")

def get_current_period() -> str:
    """Get current period in YYYY-MM format"""
    return datetime.now().strftime("%Y-%m")

def get_previous_period() -> str:
    """Get previous month period in YYYY-MM format"""
    current = datetime.now()
    if current.month == 1:
        previous = current.replace(year=current.year - 1, month=12)
    else:
        previous = current.replace(month=current.month - 1)
    return previous.strftime("%Y-%m")

def get_period_for_date(year: int, month: int) -> str:
    """Get period string for specific year/month"""
    return f"{year:04d}-{month:02d}"

def parse_period(period_str: str) -> tuple:
    """Parse period string to (year, month)"""
    try:
        year, month = period_str.split('-')
        return int(year), int(month)
    except:
        current = datetime.now()
        return current.year, current.month

def _is_valid_period_format(folder_name: str) -> bool:
    """Check if folder name matches YYYY-MM format"""
    import re
    pattern = r'^\d{4}-\d{2}$'
    return bool(re.match(pattern, folder_name))

def get_raw_files_for_period(period: str) -> List[str]:
    """Get list of raw CSV files for a specific period"""
    from pathlib import Path
    
    raw_period_path = Path(f"data/raw/{period}")
    csv_files = []
    
    if raw_period_path.exists():
        csv_files = [f.name for f in raw_period_path.glob("*.csv")]
    
    return csv_files

def detect_periods_with_data() -> Dict[str, Dict[str, int]]:
    """Detect all periods and count files in each layer"""
    from pathlib import Path
    
    periods_info = {}
    
    # Check raw data
    raw_periods = get_available_raw_periods()
    for period in raw_periods:
        periods_info[period] = {
            'raw_files': len(get_raw_files_for_period(period)),
            'bronze_files': 0,
            'silver_files': 0,
            'gold_files': 0
        }
    
    # Check MinIO buckets (if available)
    try:
        from src.storage.minio_client import get_minio_client
        minio_client = get_minio_client()
        
        # Bronze bucket
        bronze_files = minio_client.list_bronze_files()
        for period in bronze_files:
            if period not in periods_info:
                periods_info[period] = {'raw_files': 0, 'bronze_files': 0, 'silver_files': 0, 'gold_files': 0}
            periods_info[period]['bronze_files'] = len(bronze_files[period])
        
        # Silver bucket
        silver_files = minio_client.list_silver_files()
        for period in silver_files:
            if period not in periods_info:
                periods_info[period] = {'raw_files': 0, 'bronze_files': 0, 'silver_files': 0, 'gold_files': 0}
            periods_info[period]['silver_files'] = len(silver_files[period])
        
        # Gold bucket
        gold_files = minio_client.list_gold_files()
        for period in gold_files:
            if period not in periods_info:
                periods_info[period] = {'raw_files': 0, 'bronze_files': 0, 'silver_files': 0, 'gold_files': 0}
            periods_info[period]['gold_files'] = len(gold_files[period])
            
    except Exception as e:
        print(f"⚠️ Could not check MinIO buckets: {e}")
    
    return periods_info

# Data files patterns (dynamic based on period)
def get_data_files_for_period(period: str) -> Dict[str, str]:
    """Get data file names for a specific period"""
    year, month = parse_period(period)
    
    return {
        "statement": f"etsy_statement_{year}_{month}.csv",
        "deposits": f"EtsyDeposits{year}-{month}.csv", 
        "direct_checkout": f"EtsyDirectCheckoutPayments{year}-{month}.csv",
        "listing": "EtsyListingsDownload.csv",  # Usually doesn't change by month
        "sold_order_items": f"EtsySoldOrderItems{year}-{month}.csv",
        "sold_orders": f"EtsySoldOrders{year}-{month}.csv"
    }

# Default to latest available raw period or current period
DEFAULT_PERIOD = get_latest_available_period()
DATA_FILES = get_data_files_for_period(DEFAULT_PERIOD)


# Date formats
DATE_FORMATS = {
    # Note: statement in older version, but for consistency keep per-dataset:
    "statement": "%B %d, %Y",  # January 31, 2025
    "deposits": "%B %d, %Y",  # January 31, 2025
    "sold_orders": "%m/%d/%y",  # 01/31/25
    # Sold order items has mixed date formats
    "sold_items": "%m/%d/%y",  # 01/31/25 (Sale Date)
    "sold_items_paid_shipped": "%m/%d/%Y",  # 01/31/2025 (Date Paid, Date Shipped)
    # Direct checkout may include time; prefer the full format
    "direct_checkout": "%m/%d/%Y",  # 01/31/2025
    "output": "%Y-%m-%d"  # 2025-01-31
}

# Exchange rate (e.g., VND per USD)
EXCHANGE_RATE = 24708.655