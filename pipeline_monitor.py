#!/usr/bin/env python3
"""
PIPELINE MONITOR: Monitor pipeline status từ MinIO metadata bucket
Không cần PostgreSQL - chỉ đọc từ MinIO metadata
"""

import sys
import json
from pathlib import Path
from datetime import datetime

# Setup Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'src'))

from src.metadata.pipeline_metadata import PipelineMetadataManager

def main():
    """Main monitoring function"""
    print("📊 PIPELINE METADATA MONITOR")
    print("=" * 60)
    print("📡 Reading metadata from MinIO bucket only")
    print()
    
    try:
        manager = PipelineMetadataManager()
        
        # Get all periods status
        all_status = manager.list_all_periods_status()
        
        if not all_status:
            print("❌ No pipeline metadata found in MinIO!")
            print("💡 Run some pipelines first to generate metadata")
            return
        
        # Summary statistics
        total_periods = len(all_status)
        completed_periods = sum(1 for s in all_status.values() if s['overall_status'] == 'completed')
        failed_periods = sum(1 for s in all_status.values() if s['overall_status'] == 'failed')
        partial_periods = sum(1 for s in all_status.values() if s['overall_status'] == 'partial')
        
        print(f"📈 SUMMARY: {total_periods} periods tracked")
        print(f"   ✅ Completed: {completed_periods}")
        print(f"   🟡 Partial: {partial_periods}")
        print(f"   ❌ Failed: {failed_periods}")
        print()
        
        # Detailed status table
        print("📋 DETAILED STATUS:")
        print("-" * 90)
        print(f"{'Period':<10} {'Status':<12} {'Progress':<10} {'Ingest':<8} {'Transform':<10} {'Aggregate':<10} {'Model':<8}")
        print("-" * 90)
        
        for period in sorted(all_status.keys()):
            status = all_status[period]
            overall = status['overall_status']
            progress = f"{status['completed_stages']}/{status['total_stages']}"
            
            # Stage statuses
            stages = status['stages']
            ingest_st = get_short_status(stages.get('ingest', {}).get('status', 'not_started'))
            transform_st = get_short_status(stages.get('transform', {}).get('status', 'not_started'))
            aggregate_st = get_short_status(stages.get('aggregate', {}).get('status', 'not_started'))
            model_st = get_short_status(stages.get('model', {}).get('status', 'not_started'))
            
            print(f"{period:<10} {overall:<12} {progress:<10} {ingest_st:<8} {transform_st:<10} {aggregate_st:<10} {model_st:<8}")
        
        # Failed stages details
        failed_stages = []
        for period, status in all_status.items():
            for stage_name, stage_info in status['stages'].items():
                if stage_info['status'] == 'failed':
                    failed_stages.append({
                        'period': period,
                        'stage': stage_name,
                        'error': stage_info.get('error', 'Unknown error'),
                        'last_modified': stage_info.get('last_modified', 'Unknown')
                    })
        
        if failed_stages:
            print(f"\n❌ FAILED STAGES ({len(failed_stages)}):")
            print("-" * 80)
            for failure in failed_stages:
                print(f"🔴 {failure['period']}-{failure['stage']}")
                print(f"   Error: {failure['error']}")
                print(f"   Last run: {failure['last_modified']}")
                print()
        
        # Recent activity
        recent_activity = []
        for period, status in all_status.items():
            for stage_name, stage_info in status['stages'].items():
                if stage_info.get('last_modified'):
                    recent_activity.append({
                        'period': period,
                        'stage': stage_name,
                        'status': stage_info['status'],
                        'last_modified': stage_info['last_modified'],
                        'records': stage_info.get('records_processed', 0)
                    })
        
        # Sort by last modified
        recent_activity.sort(key=lambda x: x['last_modified'], reverse=True)
        
        if recent_activity:
            print(f"🕒 RECENT ACTIVITY (Last 10):")
            print("-" * 80)
            for activity in recent_activity[:10]:
                status_emoji = get_status_emoji(activity['status'])
                print(f"{status_emoji} {activity['period']}-{activity['stage']:<12} {activity['status']:<12} ({activity['records']:,} records)")
                print(f"   {activity['last_modified']}")
                print()
        
        # Recommendations
        print("💡 RECOMMENDATIONS:")
        print("-" * 40)
        
        # Find periods needing attention
        needs_retry = [p for p, s in all_status.items() if s['overall_status'] == 'failed']
        needs_completion = [p for p, s in all_status.items() if s['overall_status'] == 'partial']
        
        if needs_retry:
            print(f"🔄 Retry failed periods: {', '.join(needs_retry)}")
            print(f"   Command: python run_enhanced_pipeline.py --retry --period {needs_retry[0]}")
        
        if needs_completion:
            print(f"🔄 Complete partial periods: {', '.join(needs_completion)}")
            print(f"   Command: python run_enhanced_pipeline.py --period {needs_completion[0]}")
        
        if not needs_retry and not needs_completion:
            print("✅ All periods are in good state!")
        
        print(f"\n🔄 Auto-process all incomplete: python run_enhanced_pipeline.py --auto-detect")
        
    except Exception as e:
        print(f"❌ Monitoring failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if 'manager' in locals():
            manager.close_connections()

def get_status_emoji(status: str) -> str:
    """Get emoji for status"""
    emoji_map = {
        'completed': '✅',
        'running': '🔄',
        'failed': '❌',
        'pending': '⏳',
        'not_started': '⚪'
    }
    return emoji_map.get(status, '❓')

def get_short_status(status: str) -> str:
    """Get short status string"""
    status_map = {
        'completed': '✅ Done',
        'running': '🔄 Run',
        'failed': '❌ Fail',
        'pending': '⏳ Wait',
        'not_started': '⚪ -'
    }
    return status_map.get(status, '❓ ?')

if __name__ == "__main__":
    main()
