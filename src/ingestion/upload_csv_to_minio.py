import os
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'src'))

import glob
from src.storage.minio_client import get_minio_client
from src.metadata.pipeline_metadata import PipelineMetadataManager
from config.config import DATA_FILES, get_current_period, get_latest_available_period
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def upload_csv_files_to_bronze(minio_client, data_folder, period):
    """Upload tất cả file CSV từ data folder vào Bronze bucket theo cấu trúc medallion"""
    # Tìm tất cả file CSV trong data folder
    csv_pattern = os.path.join(data_folder, "*.csv")
    csv_files = glob.glob(csv_pattern)

    if not csv_files:
        print(f"❌ Không tìm thấy file CSV nào trong folder: {data_folder}")
        return

    print(f"📁 Tìm thấy {len(csv_files)} file CSV để upload:")
    for file_path in csv_files:
        print(f"  - {os.path.basename(file_path)}")

    # Tạo mapping tự động từ DATA_FILES với tên chuẩn hóa
    file_name_mapping = {}
    for data_type, original_filename in DATA_FILES.items():
        standardized_filename = f"etsy_{data_type}.csv"
        file_name_mapping[original_filename.lower()] = standardized_filename

    print(f"🔍 File mapping:")
    for orig, std in file_name_mapping.items():
        print(f"  {orig} → {std}")

    # Upload từng file vào thư mục 2025-01 với tên chuẩn hóa
    uploaded_count = 0
    for file_path in csv_files:
        try:
            original_filename = os.path.basename(file_path)
            original_filename_lower = original_filename.lower()

            # Tìm tên file chuẩn hóa
            standardized_filename = None
            for original_pattern, standard_name in file_name_mapping.items():
                if original_pattern in original_filename_lower:
                    standardized_filename = standard_name
                    break

            if not standardized_filename:
                print(f"⚠️ Không thể chuẩn hóa tên file: {original_filename}")
                continue

            # Upload với tên file chuẩn hóa (không có thư mục csv)
            success = minio_client.upload_raw_csv_with_custom_name(
                Path(file_path),
                "",
                standardized_filename,
                period=period
            )

            if success:
                # Lấy thông tin kích thước file
                file_size = os.path.getsize(file_path)
                file_size_mb = file_size / (1024 * 1024)
                print(f"✅ Uploaded: {original_filename} → {standardized_filename} ({file_size_mb:.2f} MB)")
                uploaded_count += 1
            else:
                print(f"❌ Failed to upload: {original_filename}")

        except Exception as e:
            print(f"❌ Lỗi không xác định khi upload {os.path.basename(file_path)}: {e}")

    print(f"\n🎉 Hoàn thành! Đã upload {uploaded_count}/{len(csv_files)} file CSV vào Bronze layer")

    return uploaded_count, len(csv_files)

def main(period=None):
    """Hàm chính với metadata tracking"""
    period = period or get_latest_available_period()
    print("🚀 Bắt đầu upload CSV files vào MinIO Bronze bucket")
    print("=" * 60)
    print(f"🗓️ Period: {period}")

    # Initialize metadata manager
    metadata_manager = PipelineMetadataManager()

    # Check if stage can run
    status_check = metadata_manager.check_stage_status(period, 'upload_csv')
    if not status_check['can_run']:
        print(f"⏭️ Skipping upload: {status_check['reason']}")
        return True

    # Start stage tracking
    metadata_manager.start_stage(period, 'upload_csv', {
        'description': 'Upload CSV files to Bronze layer',
        'source_folder': f'data/raw/{period}',
        'target_bucket': 'bronze'
    })

    # Thiết lập các thông số
    data_folder = f"data/raw/{period}"

    # Kiểm tra folder data có tồn tại không
    if not os.path.exists(data_folder):
        print(f"❌ Raw data folder {data_folder} không tồn tại!")
        metadata_manager.fail_stage(period, 'upload_csv', f"Raw data folder not found: {data_folder}")
        return False

    # Tạo kết nối MinIO sử dụng MinIOClient
    try:
        minio_client = get_minio_client()
        print(f"✅ Kết nối MinIO thành công")

        # Kiểm tra bronze và silver buckets có tồn tại không
        if not minio_client.ensure_buckets_exist():
            print("❌ Bronze hoặc Silver bucket không tồn tại!")
            return

        # Upload các file CSV vào Bronze layer
        uploaded_count, total_files = upload_csv_files_to_bronze(minio_client, data_folder, period)

        # Liệt kê các file đã upload để kiểm tra
        print("\n📋 Danh sách file trong Bronze bucket:")
        bronze_files = minio_client.list_bronze_files(period)

        if not bronze_files:
            print("  (Bronze bucket trống)")
        else:
            for period, files in bronze_files.items():
                print(f"  📁 {period}:")
                for file in files:
                    print(f"    - {file}")

        print("\n✨ Script hoàn thành!")

        # Complete stage
        metadata_manager.complete_stage(
            period, 'upload_csv',
            records_processed=uploaded_count,
            details={
                'files_uploaded': uploaded_count,
                'total_files_found': total_files,
                'success_rate': f"{uploaded_count}/{total_files}",
                'bronze_bucket': 'bronze',
                'period': period
            }
        )

        return True

    except Exception as e:
        print(f"❌ Lỗi kết nối MinIO: {e}")
        metadata_manager.fail_stage(period, 'upload_csv', f"MinIO connection error: {e}")
        return False
    finally:
        if 'metadata_manager' in locals():
            metadata_manager.close_connections()

if __name__ == "__main__":
    import sys
    import argparse

    parser = argparse.ArgumentParser(description='Upload CSV files to MinIO Bronze bucket')
    parser.add_argument('--period', type=str, help='Period to upload (YYYY-MM format), auto-detects latest if not specified')

    args = parser.parse_args()
    success = main(period=args.period)
    sys.exit(0 if success else 1)
