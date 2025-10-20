"""
Standalone entrypoint to build the Star Schema (Dimensions + Facts).

This file focuses ONLY on building/loading the star schema. Gold layer
is handled separately in src/pipelines/build_gold.py
"""

from typing import Dict, Any
import pandas as pd
import logging
import sys
from pathlib import Path

# Ensure project root and src/ are on sys.path when run as a script
PROJECT_ROOT = Path(__file__).resolve().parents[2]  # .../etsy_data
SRC_DIR = PROJECT_ROOT / 'src'
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from src.processing.silver_to_gold.star_schema import StarSchema
from src.storage.minio_client import get_minio_client

logger = logging.getLogger(__name__)


def build_star_schema(datasets: Dict[str, pd.DataFrame], *, save: bool = True) -> Dict[str, pd.DataFrame]:
    """Build the complete star schema using the refactored builder.

    Expected dataset keys if available:
      - 'listing'
      - 'sold_orders'
      - 'sold_order_items'
      - 'statement'
      - 'deposits'
      - 'direct_checkout'
    """
    builder = StarSchema()
    star_schema = builder.build_complete_star_schema(datasets)
    if save:
        builder.save_star_schema(star_schema, 
                               postgres_clear_existing=True)
    return star_schema


def save_star_schema(star_schema: Dict[str, pd.DataFrame]) -> Dict[str, bool]:
    """Persist built star schema to PostgreSQL."""
    builder = StarSchema()
    return builder.save_star_schema(star_schema, 
                                   postgres_clear_existing=True)


def build_and_save_star_schema(datasets: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
    """Convenience wrapper: build the star schema and save it to PostgreSQL."""
    return build_star_schema(datasets, save=True)


if __name__ == "__main__":
    import argparse
    
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    
    parser = argparse.ArgumentParser(description="Build the Star Schema from MinIO Silver and save to PostgreSQL.")
    parser.add_argument("--period", type=str, required=True, help="Period (YYYY-MM) to read from MinIO Silver")
    args = parser.parse_args()
    
    datasets: Dict[str, pd.DataFrame] = {}
    
    # Default source: MinIO Silver
    client = get_minio_client()
    period = args.period
    candidates = {
        "listing": "etsy_listing.parquet",
        "sold_orders": "etsy_sold_orders.parquet",
        "sold_order_items": "etsy_sold_order_items.parquet",
        "statement": "etsy_statement.parquet",
        "deposits": "etsy_deposits.parquet",
        "direct_checkout": "etsy_direct_checkout.parquet",
    }
    found_any = False
    for name, filename in candidates.items():
        df = client.read_silver_parquet(filename, period)
        if isinstance(df, pd.DataFrame) and not df.empty:
            datasets[name] = df
            found_any = True
            logger.info(f"Loaded {name} from MinIO silver: {period}/{filename}")
        else:
            logger.info(f"Not found or empty: {period}/{filename}")
    if not found_any:
        logger.error(f"No silver parquet files found in MinIO for period {period}. Nothing to build.")
        sys.exit(1)
    
    # Build and save to PostgreSQL
    star_schema = build_star_schema(datasets)
    
    logger.info(f"Built star schema with tables: {list(star_schema.keys())}")
    
    # Show table sizes
    for table_name, df in star_schema.items():
        logger.info(f"📊 {table_name}: {len(df):,} rows")
    
    logger.info("✅ Star schema saved to PostgreSQL successfully!")
