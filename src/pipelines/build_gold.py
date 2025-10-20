"""
Standalone entrypoint to build Gold layer datasets from PostgreSQL.

This file focuses ONLY on building/saving Gold datasets. Star schema
construction is handled separately in src/pipelines/build_star_schema.py
"""

import logging
from typing import Dict, Any
from src.processing.silver_to_gold.gold_layer_builder import GoldLayerBuilder

logger = logging.getLogger(__name__)


def build_gold(postgres_config: Dict[str, str], period: str) -> Dict[str, Any]:
    """Build all Gold datasets for a given period (YYYY-MM)."""
    builder = GoldLayerBuilder(postgres_config=postgres_config, period=period)
    return builder.build_all_gold_datasets()


if __name__ == "__main__":
    logger.info("build_gold.py is an entrypoint. Provide postgres_config and period programmatically.")
    logger.info("Import and call build_gold(postgres_config, period) from your pipeline.")


