"""
PIPELINE METADATA MANAGER: Quản lý state của pipeline stages
- Lưu JSON state vào MinIO metadata bucket
- Check state trước khi chạy stage  
- Handle retry logic và error tracking
- Không sử dụng PostgreSQL - chỉ MinIO metadata bucket
"""

import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from io import BytesIO
from src.storage.minio_client import get_minio_client

logger = logging.getLogger(__name__)

class PipelineMetadataManager:
    """Manager cho pipeline metadata tracking - chỉ sử dụng MinIO"""
    
    def __init__(self):
        self.minio_client = get_minio_client()
        
        # Pipeline stages
        self.STAGES = ['ingest', 'transform', 'aggregate', 'model']
        self.STATUS_PENDING = 'pending'
        self.STATUS_RUNNING = 'running'
        self.STATUS_COMPLETED = 'completed'
        self.STATUS_FAILED = 'failed'
        
        logger.info("🔧 Pipeline Metadata Manager initialized (MinIO only)")
    
    def get_metadata_object_name(self, period: str, stage: str) -> str:
        """Get MinIO object name for metadata"""
        return f"{period}-{stage}.json"
    
    def load_stage_metadata(self, period: str, stage: str) -> Optional[Dict[str, Any]]:
        """Load metadata cho một stage từ MinIO"""
        object_name = self.get_metadata_object_name(period, stage)
        
        try:
            response = self.minio_client.client.get_object(
                self.minio_client.metadata_bucket, 
                object_name
            )
            metadata_data = response.read()
            metadata = json.loads(metadata_data.decode('utf-8'))
            
            logger.info(f"📖 Loaded metadata for {period}-{stage}: {metadata['status']}")
            return metadata
            
        except Exception as e:
            logger.info(f"📄 No existing metadata for {period}-{stage}: {e}")
            return None
        finally:
            if 'response' in locals():
                response.close()
                response.release_conn()
    
    def save_stage_metadata(self, metadata: Dict[str, Any]) -> bool:
        """Save metadata cho một stage vào MinIO"""
        period = metadata['month']
        stage = metadata['stage']
        object_name = self.get_metadata_object_name(period, stage)
        
        try:
            # Add/update timestamps
            metadata['last_modified'] = datetime.now(timezone.utc).isoformat()
            
            # Convert to JSON bytes
            metadata_json = json.dumps(metadata, indent=2, default=str)
            metadata_bytes = metadata_json.encode('utf-8')
            metadata_buffer = BytesIO(metadata_bytes)
            
            # Upload to MinIO
            self.minio_client.client.put_object(
                bucket_name=self.minio_client.metadata_bucket,
                object_name=object_name,
                data=metadata_buffer,
                length=len(metadata_bytes),
                content_type='application/json'
            )
            
            logger.info(f"💾 Saved metadata for {period}-{stage}: {metadata['status']}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to save metadata for {period}-{stage}: {e}")
            return False
    
    
    def check_stage_status(self, period: str, stage: str) -> Dict[str, Any]:
        """Check if stage can be run or should be skipped"""
        metadata = self.load_stage_metadata(period, stage)
        
        if not metadata:
            return {
                'can_run': True,
                'reason': 'No previous run found',
                'metadata': None
            }
        
        status = metadata.get('status')
        
        if status == self.STATUS_COMPLETED:
            # Check if we need to reprocess based on data freshness
            # For now, assume completed means we can skip
            return {
                'can_run': False,
                'reason': f'Stage already completed at {metadata.get("last_modified")}',
                'metadata': metadata
            }
        
        elif status == self.STATUS_FAILED:
            retry_count = metadata.get('retry_count', 0)
            if retry_count >= 3:
                return {
                    'can_run': False,
                    'reason': f'Stage failed after {retry_count} retries',
                    'metadata': metadata
                }
            else:
                return {
                    'can_run': True,
                    'reason': f'Retrying failed stage (attempt {retry_count + 1}/3)',
                    'metadata': metadata
                }
        
        elif status == self.STATUS_RUNNING:
            return {
                'can_run': False,
                'reason': 'Stage is currently running',
                'metadata': metadata
            }
        
        else:
            return {
                'can_run': True,
                'reason': f'Previous status: {status}',
                'metadata': metadata
            }
    
    def start_stage(self, period: str, stage: str, details: Dict[str, Any] = None) -> Dict[str, Any]:
        """Mark stage as started"""
        existing_metadata = self.load_stage_metadata(period, stage)
        retry_count = 0
        
        if existing_metadata and existing_metadata.get('status') == self.STATUS_FAILED:
            retry_count = existing_metadata.get('retry_count', 0) + 1
        
        metadata = {
            'month': period,
            'stage': stage,
            'status': self.STATUS_RUNNING,
            'started_at': datetime.now(timezone.utc).isoformat(),
            'records_processed': 0,
            'error': None,
            'retry_count': retry_count,
            'details': details or {}
        }
        
        self.save_stage_metadata(metadata)
        logger.info(f"🚀 Started stage {period}-{stage}")
        return metadata
    
    def complete_stage(self, period: str, stage: str, records_processed: int = 0, details: Dict[str, Any] = None) -> bool:
        """Mark stage as completed"""
        existing_metadata = self.load_stage_metadata(period, stage) or {}
        
        metadata = {
            **existing_metadata,
            'month': period,
            'stage': stage,
            'status': self.STATUS_COMPLETED,
            'completed_at': datetime.now(timezone.utc).isoformat(),
            'records_processed': records_processed,
            'error': None,
            'details': {**existing_metadata.get('details', {}), **(details or {})}
        }
        
        success = self.save_stage_metadata(metadata)
        if success:
            logger.info(f"✅ Completed stage {period}-{stage} ({records_processed} records)")
        return success
    
    def fail_stage(self, period: str, stage: str, error_message: str, details: Dict[str, Any] = None) -> bool:
        """Mark stage as failed"""
        existing_metadata = self.load_stage_metadata(period, stage) or {}
        retry_count = existing_metadata.get('retry_count', 0)
        
        metadata = {
            **existing_metadata,
            'month': period,
            'stage': stage,
            'status': self.STATUS_FAILED,
            'failed_at': datetime.now(timezone.utc).isoformat(),
            'error': error_message,
            'retry_count': retry_count,
            'details': {**existing_metadata.get('details', {}), **(details or {})}
        }
        
        success = self.save_stage_metadata(metadata)
        if success:
            logger.error(f"❌ Failed stage {period}-{stage}: {error_message}")
        return success
    
    def get_pipeline_status(self, period: str) -> Dict[str, Any]:
        """Get overall pipeline status for a period"""
        pipeline_status = {
            'period': period,
            'stages': {},
            'overall_status': 'unknown',
            'completed_stages': 0,
            'total_stages': len(self.STAGES)
        }
        
        completed_count = 0
        failed_count = 0
        running_count = 0
        
        for stage in self.STAGES:
            metadata = self.load_stage_metadata(period, stage)
            if metadata:
                pipeline_status['stages'][stage] = {
                    'status': metadata['status'],
                    'last_modified': metadata.get('last_modified'),
                    'records_processed': metadata.get('records_processed', 0),
                    'error': metadata.get('error')
                }
                
                if metadata['status'] == self.STATUS_COMPLETED:
                    completed_count += 1
                elif metadata['status'] == self.STATUS_FAILED:
                    failed_count += 1
                elif metadata['status'] == self.STATUS_RUNNING:
                    running_count += 1
            else:
                pipeline_status['stages'][stage] = {
                    'status': 'not_started',
                    'last_modified': None,
                    'records_processed': 0,
                    'error': None
                }
        
        pipeline_status['completed_stages'] = completed_count
        
        # Determine overall status
        if failed_count > 0:
            pipeline_status['overall_status'] = 'failed'
        elif running_count > 0:
            pipeline_status['overall_status'] = 'running'
        elif completed_count == len(self.STAGES):
            pipeline_status['overall_status'] = 'completed'
        elif completed_count > 0:
            pipeline_status['overall_status'] = 'partial'
        else:
            pipeline_status['overall_status'] = 'not_started'
        
        return pipeline_status
    
    def list_all_periods_status(self) -> Dict[str, Dict[str, Any]]:
        """List status of all periods"""
        all_periods = {}
        
        try:
            # Get all metadata objects
            objects = self.minio_client.client.list_objects(
                self.minio_client.metadata_bucket, 
                recursive=True
            )
            
            periods_found = set()
            for obj in objects:
                # Parse period from object name (YYYY-MM-stage.json)
                if obj.object_name.endswith('.json'):
                    parts = obj.object_name.replace('.json', '').split('-')
                    if len(parts) >= 3:  # YYYY-MM-stage
                        period = f"{parts[0]}-{parts[1]}"
                        periods_found.add(period)
            
            # Get status for each period
            for period in sorted(periods_found):
                all_periods[period] = self.get_pipeline_status(period)
            
        except Exception as e:
            logger.error(f"❌ Failed to list periods status: {e}")
        
        return all_periods
    
    def cleanup_old_metadata(self, keep_months: int = 12):
        """Clean up old metadata (keep only last N months)"""
        # Implementation for cleanup if needed
        logger.info(f"🧹 Cleanup old metadata (keeping {keep_months} months)")
        pass
    
    def close_connections(self):
        """Close connections"""
        logger.info("✅ Metadata manager closed")

# ===============================================================
# CONVENIENCE FUNCTIONS
# ===============================================================

def get_metadata_manager() -> PipelineMetadataManager:
    """Get metadata manager instance"""
    return PipelineMetadataManager()

if __name__ == "__main__":
    # Test metadata manager
    manager = PipelineMetadataManager()
    
    try:
        # Test period
        test_period = "2025-01"
        
        # Test pipeline status
        status = manager.get_pipeline_status(test_period)
        print(f"Pipeline status for {test_period}:")
        print(json.dumps(status, indent=2, default=str))
        
        # List all periods
        all_status = manager.list_all_periods_status()
        print(f"\nAll periods status:")
        for period, status in all_status.items():
            print(f"{period}: {status['overall_status']} ({status['completed_stages']}/{status['total_stages']})")
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
    finally:
        manager.close_connections()
