#!/usr/bin/env python3
"""
Bronze to Silver Pipeline: Read from Bronze → Clean Data → Upload to Silver
"""

import sys
from pathlib import Path
import importlib.util
import logging
from typing import Optional

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'src'))

from src.storage.minio_client import get_minio_client
from src.metadata.pipeline_metadata import PipelineMetadataManager
from config.config import DATA_FILES, get_current_period, get_latest_available_period

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def load_processor_module(data_type: str):
    """Dynamically load processor module"""
    try:
        # Fix: Use correct path to processor files
        module_path = Path(__file__).parent.parent / "processing" / "bronze_to_silver" / f"process_{data_type}.py"
        spec = importlib.util.spec_from_file_location(f"process_{data_type}", module_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception as e:
        logging.error(f"❌ Failed to load processor for {data_type}: {e}")
        return None

def process_file(minio_client, data_type: str, filename: str, period: str) -> bool:
    """Process a single file: Bronze → Clean → Silver"""
    try:
        logging.info(f"🔄 Processing {filename} ({data_type})...")
        
        # 1. Read from Bronze bucket
        logging.info(f"  📥 Reading from bronze/{period}/{filename}")
        df = minio_client.read_bronze_csv(filename, period)
        if df is None:
            logging.error(f"  ❌ Failed to read {filename} from bronze")
            return False
        
        logging.info(f"  ✅ Read {len(df)} rows from bronze")
        
        # 2. Load and run cleaning processor
        processor = load_processor_module(data_type)
        if processor is None:
            logging.error(f"  ❌ No processor found for {data_type}")
            return False
        
        # Check if processor has clean function
        clean_function_name = f"clean_{data_type}_data"
        if hasattr(processor, clean_function_name):
            clean_function = getattr(processor, clean_function_name)
            logging.info(f"  🧹 Cleaning data with {clean_function_name}...")
            df_clean = clean_function(df)
        else:
            logging.warning(f"  ⚠️ No clean function found, using original data")
            df_clean = df
        
        if df_clean is None or len(df_clean) == 0:
            logging.error(f"  ❌ Cleaning failed or resulted in empty data")
            return False
        
        logging.info(f"  ✅ Cleaned data: {len(df_clean)} rows")
        
        # 3. Upload to Silver bucket as Parquet
        # Keep original filename but change to .parquet
        parquet_filename = f"etsy_{data_type}.parquet"
        logging.info(f"  📤 Uploading to silver/{period}/{parquet_filename} (Parquet)")
        success = minio_client.upload_silver_parquet(df_clean, parquet_filename, period)
        
        if success:
            logging.info(f"  ✅ Successfully processed {filename}")
            return True
        else:
            logging.error(f"  ❌ Failed to upload {filename} to silver")
            return False
            
    except Exception as e:
        logging.error(f"  ❌ Error processing {filename}: {e}")
        return False

def main(period: Optional[str] = None):
    """Main pipeline function với metadata tracking"""
    # Dynamic period handling
    process_period = period or get_latest_available_period()
    logging.info("🚀 Bronze to Silver Pipeline")
    logging.info("=" * 50)
    logging.info(f"🗓️ Processing period: {process_period}")

    # Initialize metadata manager
    metadata_manager = PipelineMetadataManager()

    # Check if stage can run
    status_check = metadata_manager.check_stage_status(process_period, 'bronze_to_silver')
    if not status_check['can_run']:
        logging.info(f"⏭️ Skipping bronze_to_silver: {status_check['reason']}")
        return True

    # Start stage tracking
    metadata_manager.start_stage(process_period, 'bronze_to_silver', {
        'description': 'Transform Bronze CSV data to Silver Parquet',
        'source_bucket': 'bronze',
        'target_bucket': 'silver',
        'source_path': f'bronze/{process_period}/',
        'target_path': f'silver/{process_period}/'
    })

    # Map MinIO standardized filenames to data types
    # MinIO files are named like: etsy_deposits.csv, etsy_statement.csv, etc.
    file_mappings = {
        "etsy_statement.csv": "statement",
        "etsy_deposits.csv": "deposits",
        "etsy_direct_checkout.csv": "direct_checkout",
        "etsy_listing.csv": "listing",
        "etsy_sold_order_items.csv": "sold_order_items",
        "etsy_sold_orders.csv": "sold_orders"
    }
    
    logging.info(f"🔍 File mappings:")
    for filename, data_type in file_mappings.items():
        logging.info(f"  {filename} → {data_type}")
    
    # Use the dynamic period
    
    try:
        # Initialize MinIO client
        minio_client = get_minio_client()
        logging.info("✅ MinIO client initialized")
        
        # Check buckets exist
        if not minio_client.ensure_buckets_exist():
            logging.error("❌ Required buckets not found!")
            return False
        
        # List files in bronze bucket
        logging.info(f"\n📁 Files in bronze bucket ({process_period}):")
        bronze_files = minio_client.list_bronze_files(process_period)
        
        if not bronze_files or process_period not in bronze_files:
            logging.error(f"❌ No files found in bronze/{process_period}")
            return False
        
        available_files = bronze_files[process_period]
        logging.info(f"Found {len(available_files)} files: {available_files}")
        
        # Process each file
        results = []
        for filename in available_files:
            if filename in file_mappings:
                data_type = file_mappings[filename]
                success = process_file(minio_client, data_type, filename, process_period)
                results.append((filename, data_type, success))
            else:
                logging.warning(f"⚠️ No processor mapping for {filename}")
                results.append((filename, "unknown", False))
        
        # Summary
        logging.info(f"\n📊 PROCESSING SUMMARY")
        logging.info("=" * 50)
        
        successful = 0
        for filename, data_type, success in results:
            status = "✅" if success else "❌"
            logging.info(f"{filename:<35} {data_type:<20} {status}")
            if success:
                successful += 1
        
        logging.info(f"\nTotal: {successful}/{len(results)} files processed successfully")

        # Complete stage
        metadata_manager.complete_stage(
            process_period, 'bronze_to_silver',
            records_processed=successful,
            details={
                'files_processed': successful,
                'total_files': len(results),
                'success_rate': f"{successful}/{len(results)}",
                'silver_bucket': 'silver',
                'period': process_period,
                'file_mappings': file_mappings
            }
        )

        # List silver bucket contents
        logging.info(f"\n📁 Files in silver bucket ({process_period}):")
        silver_files = minio_client.list_silver_files(process_period)
        if silver_files and process_period in silver_files:
            for filename in silver_files[process_period]:
                logging.info(f"  - {filename}")
        else:
            logging.info("  (No files found)")

        success = successful == len(results)
        return success

    except Exception as e:
        logging.error(f"❌ Pipeline failed: {e}")
        metadata_manager.fail_stage(process_period, 'bronze_to_silver', f"Pipeline error: {e}")
        return False
    finally:
        if 'metadata_manager' in locals():
            metadata_manager.close_connections()

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Bronze to Silver Pipeline with metadata tracking')
    parser.add_argument('--period', type=str, help='Period to process (YYYY-MM format), auto-detects latest if not specified')

    args = parser.parse_args()
    success = main(period=args.period)
    sys.exit(0 if success else 1)