#!/usr/bin/env python3
"""
RUN ENHANCED PIPELINE WITH METADATA TRACKING
Usage:
    python run_enhanced_pipeline.py                          # Run full pipeline for latest period
    python run_enhanced_pipeline.py --period 2025-01        # Run for specific period
    python run_enhanced_pipeline.py --stages ingest transform # Run specific stages
    python run_enhanced_pipeline.py --status                 # Show status
    python run_enhanced_pipeline.py --status-all            # Show all periods status
    python run_enhanced_pipeline.py --retry                 # Retry failed stages
    python run_enhanced_pipeline.py --auto-detect           # Process all incomplete periods
"""

import os
import sys
import argparse
from pathlib import Path
from datetime import datetime
from typing import List, Dict

# Setup Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'src'))

from src.pipelines.enhanced_pipeline_with_metadata import (
    EnhancedEtsyPipeline, 
    run_enhanced_pipeline,
    get_pipeline_status,
    list_all_pipelines_status
)
from config.config import (
    get_latest_available_period, 
    detect_periods_with_data,
    get_available_raw_periods
)

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(
        description='Enhanced Etsy Pipeline with Metadata Tracking',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run_enhanced_pipeline.py                    # Full pipeline, latest period
  python run_enhanced_pipeline.py --period 2025-01   # Specific period
  python run_enhanced_pipeline.py --stages ingest    # Only ingest stage
  python run_enhanced_pipeline.py --status           # Show status
  python run_enhanced_pipeline.py --retry            # Retry failed stages
  python run_enhanced_pipeline.py --auto-detect      # Process all incomplete
        """
    )
    
    parser.add_argument(
        '--period', 
        type=str, 
        help='Period to process (YYYY-MM format), defaults to latest available'
    )
    parser.add_argument(
        '--stages', 
        nargs='+',
        choices=['ingest', 'transform', 'aggregate', 'model'], 
        help='Specific stages to run (default: all stages)'
    )
    parser.add_argument(
        '--status', 
        action='store_true',
        help='Show pipeline status for period'
    )
    parser.add_argument(
        '--status-all', 
        action='store_true',
        help='Show status for all periods'
    )
    parser.add_argument(
        '--retry', 
        action='store_true',
        help='Retry failed stages for period'
    )
    parser.add_argument(
        '--auto-detect', 
        action='store_true',
        help='Auto-detect and process all incomplete periods'
    )
    parser.add_argument(
        '--list-periods', 
        action='store_true',
        help='List available periods with data'
    )
    
    args = parser.parse_args()
    
    # Handle different commands
    if args.status_all:
        show_all_status()
    elif args.list_periods:
        list_available_periods()
    elif args.status:
        show_status(args.period)
    elif args.auto_detect:
        auto_detect_and_process()
    elif args.retry:
        retry_failed_stages(args.period)
    else:
        run_pipeline(args.period, args.stages)

def show_all_status():
    """Show status for all periods"""
    print("📊 ALL PIPELINE PERIODS STATUS")
    print("=" * 80)
    
    try:
        all_status = list_all_pipelines_status()
        
        if not all_status:
            print("❌ No pipeline runs found")
            return
        
        # Header
        print(f"{'Period':<10} {'Status':<12} {'Progress':<10} {'Ingest':<8} {'Transform':<10} {'Aggregate':<10} {'Model':<8}")
        print("-" * 80)
        
        # Data rows
        for period in sorted(all_status.keys()):
            status = all_status[period]
            overall = status['overall_status']
            progress = f"{status['completed_stages']}/{status['total_stages']}"
            
            # Stage statuses
            stages = status['stages']
            ingest_status = get_short_status(stages.get('ingest', {}).get('status', 'not_started'))
            transform_status = get_short_status(stages.get('transform', {}).get('status', 'not_started'))
            aggregate_status = get_short_status(stages.get('aggregate', {}).get('status', 'not_started'))
            model_status = get_short_status(stages.get('model', {}).get('status', 'not_started'))
            
            print(f"{period:<10} {overall:<12} {progress:<10} {ingest_status:<8} {transform_status:<10} {aggregate_status:<10} {model_status:<8}")
        
        # Summary
        completed_count = sum(1 for s in all_status.values() if s['overall_status'] == 'completed')
        failed_count = sum(1 for s in all_status.values() if s['overall_status'] == 'failed')
        partial_count = sum(1 for s in all_status.values() if s['overall_status'] == 'partial')
        
        print(f"\n📈 Summary: {completed_count} completed, {partial_count} partial, {failed_count} failed")
        
    except Exception as e:
        print(f"❌ Failed to get status: {e}")

def show_status(period: str = None):
    """Show status for specific period"""
    try:
        status = get_pipeline_status(period)
        period = status['period']
        
        print(f"📊 PIPELINE STATUS: {period}")
        print("=" * 50)
        print(f"Overall Status: {status['overall_status']}")
        print(f"Progress: {status['completed_stages']}/{status['total_stages']} stages")
        print()
        
        print("Stage Details:")
        print("-" * 50)
        for stage_name, stage_info in status['stages'].items():
            status_emoji = get_status_emoji(stage_info['status'])
            records = stage_info.get('records_processed', 0)
            last_run = stage_info.get('last_modified', 'Never')
            
            print(f"{status_emoji} {stage_name:<12}: {stage_info['status']:<12} ({records:,} records)")
            if stage_info.get('error'):
                print(f"    Error: {stage_info['error']}")
            if last_run != 'Never':
                print(f"    Last run: {last_run}")
        
    except Exception as e:
        print(f"❌ Failed to get status: {e}")

def list_available_periods():
    """List available periods with data status"""
    print("📅 AVAILABLE PERIODS WITH DATA")
    print("=" * 60)
    
    try:
        periods_info = detect_periods_with_data()
        
        if not periods_info:
            print("❌ No periods found!")
            print("💡 Add data to data/raw/YYYY-MM/ folders")
            return
        
        # Header
        print(f"{'Period':<10} {'Raw':<5} {'Bronze':<7} {'Silver':<7} {'Gold':<5} {'Pipeline':<12}")
        print("-" * 60)
        
        # Get pipeline status for comparison
        pipeline_status = {}
        try:
            all_pipeline_status = list_all_pipelines_status()
            pipeline_status = all_pipeline_status
        except:
            pass
        
        for period in sorted(periods_info.keys()):
            info = periods_info[period]
            raw_count = info['raw_files']
            bronze_count = info['bronze_files']
            silver_count = info['silver_files']
            gold_count = info['gold_files']
            
            # Pipeline status
            pipeline_st = pipeline_status.get(period, {}).get('overall_status', 'not_started')
            
            print(f"{period:<10} {raw_count:<5} {bronze_count:<7} {silver_count:<7} {gold_count:<5} {pipeline_st:<12}")
        
        print("\n💡 Recommendations:")
        
        # Find periods that need processing
        incomplete_periods = []
        for period, info in periods_info.items():
            pipeline_st = pipeline_status.get(period, {}).get('overall_status', 'not_started')
            if info['raw_files'] > 0 and pipeline_st != 'completed':
                incomplete_periods.append(period)
        
        if incomplete_periods:
            print(f"🔄 Periods needing processing: {', '.join(incomplete_periods)}")
            print(f"   Command: python run_enhanced_pipeline.py --auto-detect")
        else:
            print("✅ All periods with raw data have been processed")
        
    except Exception as e:
        print(f"❌ Failed to list periods: {e}")

def auto_detect_and_process():
    """Auto-detect and process all incomplete periods"""
    print("🤖 AUTO-DETECT MODE: Processing incomplete periods")
    print("=" * 60)
    
    try:
        # Get periods that need processing
        periods_info = detect_periods_with_data()
        pipeline_status = list_all_pipelines_status()
        
        periods_to_process = []
        for period, info in periods_info.items():
            pipeline_st = pipeline_status.get(period, {}).get('overall_status', 'not_started')
            if info['raw_files'] > 0 and pipeline_st != 'completed':
                periods_to_process.append(period)
        
        if not periods_to_process:
            print("✅ All periods are already completed!")
            return
        
        print(f"🎯 Found {len(periods_to_process)} periods to process: {periods_to_process}")
        print()
        
        # Process each period
        successful_periods = []
        failed_periods = []
        
        for i, period in enumerate(periods_to_process, 1):
            print(f"\n{'='*60}")
            print(f"🔄 Processing period {i}/{len(periods_to_process)}: {period}")
            print(f"{'='*60}")
            
            try:
                success = run_enhanced_pipeline(period=period)
                if success:
                    successful_periods.append(period)
                    print(f"✅ Successfully processed {period}")
                else:
                    failed_periods.append(period)
                    print(f"❌ Failed to process {period}")
            except Exception as e:
                failed_periods.append(period)
                print(f"❌ Error processing {period}: {e}")
        
        # Summary
        print(f"\n{'='*60}")
        print("📊 AUTO-DETECT SUMMARY")
        print(f"{'='*60}")
        print(f"✅ Successful: {len(successful_periods)} periods")
        for period in successful_periods:
            print(f"   - {period}")
        
        if failed_periods:
            print(f"\n❌ Failed: {len(failed_periods)} periods")
            for period in failed_periods:
                print(f"   - {period}")
        
        print(f"\n🎉 Auto-detect completed: {len(successful_periods)}/{len(periods_to_process)} periods processed")
        
    except Exception as e:
        print(f"❌ Auto-detect failed: {e}")

def retry_failed_stages(period: str = None):
    """Retry failed stages for a period"""
    try:
        pipeline = EnhancedEtsyPipeline(period=period)
        print(f"🔄 Retrying failed stages for period: {pipeline.period}")
        
        success = pipeline.retry_failed_stages()
        
        if success:
            print("✅ Retry completed successfully!")
        else:
            print("❌ Retry failed!")
            sys.exit(1)
            
    except Exception as e:
        print(f"❌ Retry error: {e}")
        sys.exit(1)
    finally:
        if 'pipeline' in locals():
            pipeline.close_connections()

def run_pipeline(period: str = None, stages: List[str] = None):
    """Run the enhanced pipeline"""
    try:
        print("🚀 ENHANCED ETSY PIPELINE WITH METADATA TRACKING")
        print("=" * 60)
        
        if not period:
            period = get_latest_available_period()
            print(f"📅 Auto-detected latest period: {period}")
        else:
            print(f"📅 Processing period: {period}")
        
        if stages:
            print(f"🎯 Running stages: {', '.join(stages)}")
        else:
            print("🎯 Running all stages: ingest → transform → model → aggregate")
        
        print()
        
        success = run_enhanced_pipeline(period=period, stages=stages)
        
        if success:
            print("\n🎉 Pipeline completed successfully!")
            sys.exit(0)
        else:
            print("\n💥 Pipeline failed!")
            sys.exit(1)
            
    except Exception as e:
        print(f"❌ Pipeline error: {e}")
        sys.exit(1)

def get_status_emoji(status: str) -> str:
    """Get emoji for status"""
    status_map = {
        'completed': '✅',
        'running': '🔄',
        'failed': '❌',
        'pending': '⏳',
        'not_started': '⚪'
    }
    return status_map.get(status, '❓')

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
