#!/usr/bin/env python3
"""
ENHANCED ETSY PIPELINE WITH METADATA TRACKING
- Track state của từng stage trong MinIO metadata bucket
- Sync với PostgreSQL pipeline_metadata table
- Idempotent processing với retry logic
- Skip stages đã completed
"""

import logging
import os
import traceback
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from pathlib import Path

from src.metadata.pipeline_metadata import PipelineMetadataManager
from src.storage.minio_client import get_minio_client
from src.pipelines.silver_to_postgres_gold_pipeline import SilverToPostgresGoldPipeline
from src.pipelines.run_bronze_to_silver import main as bronze_to_silver_main
from config.config import (
    get_latest_available_period, parse_period, 
    detect_periods_with_data, get_raw_files_for_period
)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class EnhancedEtsyPipeline:
    """Enhanced pipeline với metadata tracking và retry logic"""
    
    def __init__(self, period: Optional[str] = None):
        self.period = period or get_latest_available_period()
        self.year, self.month = parse_period(self.period)
        
        # Configuration - chỉ cần cho PostgreSQL data loading
        self.postgres_config = {
            'host': os.getenv('POSTGRES_HOST', 'localhost'),
            'port': os.getenv('POSTGRES_PORT', '5432'),
            'database': os.getenv('POSTGRES_DB', 'etsy'),
            'user': os.getenv('POSTGRES_USER', 'etsy'),
            'password': os.getenv('POSTGRES_PASSWORD', 'etsy')
        }
        
        # Initialize metadata manager (chỉ MinIO)
        self.metadata_manager = PipelineMetadataManager()
        self.minio_client = get_minio_client()
        
        logger.info(f"🔧 Enhanced Pipeline initialized for period: {self.period}")
    
    def setup_infrastructure(self):
        """Setup required infrastructure"""
        logger.info("🏗️ Setting up infrastructure...")
        
        # Check buckets (including metadata bucket)
        if not self.minio_client.ensure_buckets_exist():
            raise Exception("Required buckets not found!")
        
        logger.info("✅ Infrastructure setup completed")
    
    def stage_ingest(self) -> bool:
        """Stage 1: Ingest raw data to Bronze layer"""
        stage = 'ingest'
        
        # Check if stage can run
        status_check = self.metadata_manager.check_stage_status(self.period, stage)
        if not status_check['can_run']:
            logger.info(f"⏭️ Skipping {stage}: {status_check['reason']}")
            return True
        
        logger.info(f"🚀 Starting stage: {stage}")
        
        try:
            # Start stage tracking
            self.metadata_manager.start_stage(self.period, stage, {
                'description': 'Upload raw CSV files to Bronze layer',
                'source_folder': f'data/raw/{self.period}'
            })
            
            # Check if raw data exists
            data_folder = Path(f"data/raw/{self.period}")
            if not data_folder.exists():
                raise Exception(f"Raw data folder not found: {data_folder}")
            
            csv_files = list(data_folder.glob("*.csv"))
            if not csv_files:
                raise Exception(f"No CSV files found in {data_folder}")
            
            logger.info(f"📁 Found {len(csv_files)} CSV files to process")
            
            # Upload files to Bronze
            uploaded_count = 0
            file_details = {}
            
            for csv_file in csv_files:
                # Create standardized filename mapping
                standardized_name = self._map_filename_to_standard(csv_file.name)
                
                success = self.minio_client.upload_raw_csv_with_custom_name(
                    csv_file, 
                    "", 
                    standardized_name,
                    period=self.period
                )
                
                if success:
                    file_size = csv_file.stat().st_size
                    file_details[csv_file.name] = {
                        'standardized_name': standardized_name,
                        'size_bytes': file_size,
                        'uploaded_at': datetime.now(timezone.utc).isoformat()
                    }
                    uploaded_count += 1
                    logger.info(f"✅ Uploaded: {csv_file.name} → {standardized_name}")
                else:
                    raise Exception(f"Failed to upload: {csv_file.name}")
            
            # Complete stage
            self.metadata_manager.complete_stage(
                self.period, stage, 
                records_processed=uploaded_count,
                details={
                    'files_uploaded': uploaded_count,
                    'total_files': len(csv_files),
                    'file_details': file_details,
                    'bronze_path': f'bronze/{self.period}/'
                }
            )
            
            logger.info(f"✅ Stage {stage} completed: {uploaded_count}/{len(csv_files)} files")
            return True
            
        except Exception as e:
            error_msg = f"Stage {stage} failed: {str(e)}"
            logger.error(error_msg)
            self.metadata_manager.fail_stage(self.period, stage, error_msg)
            return False
    
    def stage_transform(self) -> bool:
        """Stage 2: Transform Bronze → Silver"""
        stage = 'transform'
        
        # Check if stage can run
        status_check = self.metadata_manager.check_stage_status(self.period, stage)
        if not status_check['can_run']:
            logger.info(f"⏭️ Skipping {stage}: {status_check['reason']}")
            return True
        
        logger.info(f"🚀 Starting stage: {stage}")
        
        try:
            # Start stage tracking
            self.metadata_manager.start_stage(self.period, stage, {
                'description': 'Clean and transform Bronze data to Silver parquet',
                'source': f'bronze/{self.period}/',
                'target': f'silver/{self.period}/'
            })
            
            # Run Bronze to Silver pipeline
            success = bronze_to_silver_main(self.period)
            
            if not success:
                raise Exception("Bronze to Silver pipeline failed")
            
            # Count processed files
            silver_files = self.minio_client.list_silver_files(self.period)
            file_count = len(silver_files.get(self.period, []))
            
            # Complete stage
            self.metadata_manager.complete_stage(
                self.period, stage,
                records_processed=file_count,
                details={
                    'silver_files_created': file_count,
                    'silver_path': f'silver/{self.period}/',
                    'format': 'parquet',
                    'cleaning_applied': ['remove_duplicates', 'type_casting', 'data_validation']
                }
            )
            
            logger.info(f"✅ Stage {stage} completed: {file_count} silver files created")
            return True
            
        except Exception as e:
            error_msg = f"Stage {stage} failed: {str(e)}"
            logger.error(error_msg)
            self.metadata_manager.fail_stage(self.period, stage, error_msg)
            return False
    
    def stage_aggregate(self) -> bool:
        """Stage 3: Aggregate Silver → Gold"""
        stage = 'aggregate'
        
        # Check if stage can run
        status_check = self.metadata_manager.check_stage_status(self.period, stage)
        if not status_check['can_run']:
            logger.info(f"⏭️ Skipping {stage}: {status_check['reason']}")
            return True
        
        logger.info(f"🚀 Starting stage: {stage}")
        
        try:
            # Start stage tracking
            self.metadata_manager.start_stage(self.period, stage, {
                'description': 'Aggregate Silver data to Gold analytics',
                'source': f'silver/{self.period}/',
                'target': f'gold/{self.period}/'
            })
            
            # Initialize Silver to Gold pipeline (Gold part only)
            pipeline = SilverToPostgresGoldPipeline(period=self.period)
            pipeline.connect_minio()
            pipeline.initialize_builders()
            
            # Load Silver data
            datasets = pipeline.load_silver_data()
            if not datasets:
                raise Exception("No Silver data found")
            
            # Build Gold datasets only (skip PostgreSQL for this stage)
            pipeline.gold_builder.connect_postgres()
            gold_datasets = pipeline.gold_builder.build_all_gold_datasets()
            pipeline.gold_builder.disconnect_postgres()
            
            if not gold_datasets:
                raise Exception("No Gold datasets generated")
            
            # Save to Gold layer
            pipeline.save_to_gold_layer(gold_datasets)
            
            # Count records
            total_records = sum(len(df) for df in gold_datasets.values())
            
            # Complete stage
            self.metadata_manager.complete_stage(
                self.period, stage,
                records_processed=total_records,
                details={
                    'gold_datasets': list(gold_datasets.keys()),
                    'total_records': total_records,
                    'gold_path': f'gold/{self.period}/',
                    'aggregations': ['customer_360', 'product_performance', 'sales_summary', 'executive_kpis']
                }
            )
            
            logger.info(f"✅ Stage {stage} completed: {len(gold_datasets)} datasets, {total_records} records")
            return True
            
        except Exception as e:
            error_msg = f"Stage {stage} failed: {str(e)}"
            logger.error(error_msg)
            self.metadata_manager.fail_stage(self.period, stage, error_msg)
            return False
    
    def stage_model(self) -> bool:
        """Stage 4: Load to PostgreSQL Star Schema"""
        stage = 'model'
        
        # Check if stage can run
        status_check = self.metadata_manager.check_stage_status(self.period, stage)
        if not status_check['can_run']:
            logger.info(f"⏭️ Skipping {stage}: {status_check['reason']}")
            return True
        
        logger.info(f"🚀 Starting stage: {stage}")
        
        try:
            # Start stage tracking
            self.metadata_manager.start_stage(self.period, stage, {
                'description': 'Load data to PostgreSQL star schema',
                'target_database': self.postgres_config['database'],
                'schema_version': 'v1.0'
            })
            
            # Initialize pipeline
            pipeline = SilverToPostgresGoldPipeline(period=self.period)
            pipeline.connect_minio()
            pipeline.connect_postgres()
            pipeline.initialize_builders()
            
            # Load Silver data
            datasets = pipeline.load_silver_data()
            if not datasets:
                raise Exception("No Silver data found")
            
            # Build star schema
            star_schema = pipeline.build_star_schema(datasets)
            
            # Count records before loading
            total_records = sum(len(df) for df in star_schema.values())
            
            # Load to PostgreSQL
            pipeline.load_to_postgres(star_schema)
            
            # Count dimension updates
            dim_updates = {}
            fact_tables = []
            
            for table_name, df in star_schema.items():
                if table_name.startswith('dim_'):
                    dim_updates[table_name] = {'rows_loaded': len(df)}
                elif table_name.startswith('fact_'):
                    fact_tables.append(table_name)
            
            # Complete stage
            self.metadata_manager.complete_stage(
                self.period, stage,
                records_processed=total_records,
                details={
                    'star_schema_tables': list(star_schema.keys()),
                    'fact_tables': fact_tables,
                    'dim_updates': dim_updates,
                    'total_records_loaded': total_records,
                    'database_host': self.postgres_config['host'],
                    'database_name': self.postgres_config['database'],
                    'schema_version': 'v1.0'
                }
            )
            
            logger.info(f"✅ Stage {stage} completed: {len(star_schema)} tables, {total_records} records")
            return True
            
        except Exception as e:
            error_msg = f"Stage {stage} failed: {str(e)}"
            logger.error(error_msg)
            self.metadata_manager.fail_stage(self.period, stage, error_msg)
            return False
    
    def run_pipeline(self, stages: Optional[List[str]] = None) -> bool:
        """Run complete pipeline or specific stages"""
        logger.info(f"🚀 Starting Enhanced Pipeline for period: {self.period}")
        
        # Setup infrastructure
        try:
            self.setup_infrastructure()
        except Exception as e:
            logger.error(f"❌ Infrastructure setup failed: {e}")
            return False
        
        # Define stage execution order - MODEL must run before AGGREGATE
        all_stages = [
            ('ingest', self.stage_ingest),
            ('transform', self.stage_transform),
            ('model', self.stage_model),        # ✅ MODEL first (creates PostgreSQL tables)
            ('aggregate', self.stage_aggregate) # ✅ AGGREGATE second (queries PostgreSQL tables)
        ]
        
        # Filter stages if specified
        if stages:
            all_stages = [(name, func) for name, func in all_stages if name in stages]
        
        # Execute stages
        successful_stages = []
        failed_stages = []
        
        for stage_name, stage_func in all_stages:
            logger.info(f"\n{'='*50}")
            logger.info(f"🎯 Executing stage: {stage_name.upper()}")
            logger.info(f"{'='*50}")
            
            try:
                success = stage_func()
                if success:
                    successful_stages.append(stage_name)
                else:
                    failed_stages.append(stage_name)
                    logger.error(f"❌ Stage {stage_name} failed")
                    break  # Stop on first failure
            except Exception as e:
                failed_stages.append(stage_name)
                logger.error(f"❌ Stage {stage_name} crashed: {e}")
                logger.error(traceback.format_exc())
                break
        
        # Summary
        logger.info(f"\n{'='*60}")
        logger.info("📊 PIPELINE EXECUTION SUMMARY")
        logger.info(f"{'='*60}")
        logger.info(f"🗓️ Period: {self.period}")
        logger.info(f"✅ Successful stages: {successful_stages}")
        if failed_stages:
            logger.info(f"❌ Failed stages: {failed_stages}")
        
        # Get final pipeline status
        final_status = self.metadata_manager.get_pipeline_status(self.period)
        logger.info(f"🎯 Overall status: {final_status['overall_status']}")
        logger.info(f"📈 Progress: {final_status['completed_stages']}/{final_status['total_stages']} stages")
        
        success = len(failed_stages) == 0
        
        if success:
            logger.info("🎉 Pipeline completed successfully!")
        else:
            logger.error("💥 Pipeline failed!")
        
        return success
    
    def get_pipeline_status(self) -> Dict[str, Any]:
        """Get current pipeline status"""
        return self.metadata_manager.get_pipeline_status(self.period)
    
    def retry_failed_stages(self) -> bool:
        """Retry only failed stages"""
        status = self.get_pipeline_status()
        failed_stages = []
        
        for stage_name, stage_info in status['stages'].items():
            if stage_info['status'] == 'failed':
                failed_stages.append(stage_name)
        
        if not failed_stages:
            logger.info("✅ No failed stages to retry")
            return True
        
        logger.info(f"🔄 Retrying failed stages: {failed_stages}")
        return self.run_pipeline(stages=failed_stages)
    
    def _map_filename_to_standard(self, original_name: str) -> str:
        """Map original filename to standardized name"""
        original_lower = original_name.lower()
        
        # Mapping patterns
        patterns = {
            'statement': ['statement', 'etsy_statement'],
            'deposits': ['deposits', 'etsydeposits'],
            'direct_checkout': ['directcheckout', 'checkout', 'payments'],
            'listing': ['listing', 'listingsdownload'],
            'sold_order_items': ['soldorderitems', 'orderitems'],
            'sold_orders': ['soldorders', 'orders']
        }
        
        for data_type, keywords in patterns.items():
            for keyword in keywords:
                if keyword in original_lower:
                    return f"etsy_{data_type}.csv"
        
        # Fallback
        base_name = Path(original_name).stem
        return f"etsy_{base_name.lower()}.csv"
    
    def close_connections(self):
        """Close all connections"""
        if self.metadata_manager:
            self.metadata_manager.close_connections()

# ===============================================================
# CONVENIENCE FUNCTIONS
# ===============================================================

def run_enhanced_pipeline(period: Optional[str] = None, stages: Optional[List[str]] = None) -> bool:
    """Run enhanced pipeline with metadata tracking"""
    pipeline = EnhancedEtsyPipeline(period=period)
    
    try:
        return pipeline.run_pipeline(stages=stages)
    finally:
        pipeline.close_connections()

def get_pipeline_status(period: Optional[str] = None) -> Dict[str, Any]:
    """Get pipeline status for a period"""
    period = period or get_latest_available_period()
    manager = PipelineMetadataManager()
    
    try:
        return manager.get_pipeline_status(period)
    finally:
        manager.close_connections()

def list_all_pipelines_status() -> Dict[str, Dict[str, Any]]:
    """List status of all pipeline periods"""
    manager = PipelineMetadataManager()
    
    try:
        return manager.list_all_periods_status()
    finally:
        manager.close_connections()

# ===============================================================
# MAIN EXECUTION
# ===============================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Enhanced Etsy Pipeline with Metadata Tracking')
    parser.add_argument('--period', type=str, help='Period to process (YYYY-MM)')
    parser.add_argument('--stages', nargs='+', choices=['ingest', 'transform', 'aggregate', 'model'], help='Specific stages to run')
    parser.add_argument('--status', action='store_true', help='Show pipeline status')
    parser.add_argument('--status-all', action='store_true', help='Show all periods status')
    parser.add_argument('--retry', action='store_true', help='Retry failed stages')
    
    args = parser.parse_args()
    
    if args.status_all:
        all_status = list_all_pipelines_status()
        print("📊 ALL PIPELINE PERIODS STATUS:")
        print("=" * 60)
        for period, status in all_status.items():
            print(f"{period}: {status['overall_status']} ({status['completed_stages']}/{status['total_stages']})")
    
    elif args.status:
        status = get_pipeline_status(args.period)
        print(f"📊 PIPELINE STATUS for {status['period']}:")
        print("=" * 50)
        print(f"Overall: {status['overall_status']}")
        print(f"Progress: {status['completed_stages']}/{status['total_stages']}")
        print("\nStages:")
        for stage, info in status['stages'].items():
            print(f"  {stage}: {info['status']}")
    
    elif args.retry:
        pipeline = EnhancedEtsyPipeline(period=args.period)
        try:
            success = pipeline.retry_failed_stages()
            exit(0 if success else 1)
        finally:
            pipeline.close_connections()
    
    else:
        success = run_enhanced_pipeline(period=args.period, stages=args.stages)
        exit(0 if success else 1)
