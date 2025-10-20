#!/usr/bin/env python3
"""
READ METADATA FROM MINIO: Đọc file metadata từ MinIO bucket
"""

import sys
from pathlib import Path
import json
import pandas as pd
from io import BytesIO

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / 'src'))

from src.storage.minio_client import get_minio_client

def read_metadata_file(period="2025-01", stage="upload_csv"):
    """Đọc file metadata từ MinIO bucket"""

    # Khởi tạo MinIO client
    minio_client = get_minio_client()

    # Tạo object name theo format: {period}-{stage}.json
    object_name = f"{period}-{stage}.json"

    print(f"📖 Đọc metadata file: {object_name}")
    print("=" * 50)

    try:
        # Đọc file từ MinIO
        response = minio_client.client.get_object("metadata", object_name)
        metadata_bytes = response.read()

        # Parse JSON
        metadata_json = json.loads(metadata_bytes.decode('utf-8'))

        # Đóng response
        response.close()
        response.release_conn()

        print("✅ Đã đọc thành công metadata từ MinIO")
        print(f"📅 Period: {metadata_json.get('month', 'N/A')}")
        print(f"🎯 Stage: {metadata_json.get('stage', 'N/A')}")
        print(f"📊 Status: {metadata_json.get('status', 'N/A')}")
        print(f"⏰ Last Modified: {metadata_json.get('last_modified', 'N/A')}")
        print(f"📈 Records Processed: {metadata_json.get('records_processed', 0)}")
        print()

        # Convert thành pandas DataFrame để dễ xử lý
        # Metadata thường là single object, nhưng chúng ta có thể tạo DataFrame với 1 row
        df = pd.DataFrame([metadata_json])

        # Flatten nested details nếu có
        if 'details' in df.columns and isinstance(df['details'].iloc[0], dict):
            details_df = pd.json_normalize(df['details'])
            df = pd.concat([df.drop('details', axis=1), details_df], axis=1)

        print("📊 METADATA DATAFRAME:")
        print("=" * 50)
        print(df.to_string(index=False))
        print()

        # Hiển thị thông tin chi tiết
        if 'details' in metadata_json:
            print("📋 CHI TIẾT DETAILS:")
            print("=" * 30)
            for key, value in metadata_json['details'].items():
                print(f"• {key}: {value}")

        return df

    except Exception as e:
        print(f"❌ Lỗi khi đọc metadata file: {e}")
        return None

def list_all_metadata_files():
    """Liệt kê tất cả metadata files trong bucket"""

    minio_client = get_minio_client()

    print("📂 TẤT CẢ METADATA FILES:")
    print("=" * 40)

    try:
        objects = minio_client.client.list_objects("metadata", recursive=True)

        metadata_files = []
        for obj in objects:
            if obj.object_name.endswith('.json'):
                metadata_files.append(obj.object_name)

        if not metadata_files:
            print("❌ Không tìm thấy file metadata nào")
            return []

        for i, filename in enumerate(sorted(metadata_files), 1):
            # Parse period và stage từ filename
            parts = filename.replace('.json', '').split('-')
            if len(parts) >= 2:
                period = f"{parts[0]}-{parts[1]}"
                stage = '-'.join(parts[2:])
                print(f"{i:2d}. {filename} → Period: {period}, Stage: {stage}")
            else:
                print(f"{i:2d}. {filename}")

        return metadata_files

    except Exception as e:
        print(f"❌ Lỗi khi list metadata files: {e}")
        return []

def main():
    """Main function"""
    import argparse

    parser = argparse.ArgumentParser(description='Read metadata from MinIO bucket')
    parser.add_argument('--period', type=str, default='2025-01', help='Period (YYYY-MM)')
    parser.add_argument('--stage', type=str, default='upload_csv', help='Stage name')
    parser.add_argument('--list', action='store_true', help='List all metadata files')

    args = parser.parse_args()

    if args.list:
        list_all_metadata_files()
    else:
        # Đọc specific metadata file
        df = read_metadata_file(args.period, args.stage)

        if df is not None:
            print("\n💾 GỬI DỮ LIỆU TỚI BI TOOL:")
            print("Bạn có thể sử dụng DataFrame 'df' để:")
            print("• df.to_csv('metadata.csv') - Export to CSV")
            print("• df.to_excel('metadata.xlsx') - Export to Excel")
            print("• Integrate với Power BI, Tableau, Metabase...")

if __name__ == "__main__":
    main()
