"""
MinIO client for Bronze layer data storage
"""

import pyarrow as pa
import pyarrow.parquet as pq
from minio import Minio
from minio.error import S3Error
import pandas as pd
import io
import logging
from pathlib import Path
import os
from datetime import datetime
from dotenv import load_dotenv
import re
from src.core.utils import infer_pyarrow_schema, get_schema_for_dataframe

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)

class MinIOClient:
    """MinIO client for Bronze layer operations"""
    
    def __init__(self):
        self.client = Minio(
            endpoint=os.getenv("MINIO_ENDPOINT", "localhost:9000"),
            access_key=os.getenv("MINIO_ROOT_USER", os.getenv("MINIO_ACCESS_KEY", "minioadmin")),
            secret_key=os.getenv("MINIO_ROOT_PASSWORD", os.getenv("MINIO_SECRET_KEY", "minioadmin123")),
            secure=False
        )
        
        self.bronze_bucket = "bronze"
        self.silver_bucket = "silver"
        self.gold_bucket = "gold"
        self.metadata_bucket = "metadata"
        
    def ensure_buckets_exist(self) -> bool:
        """Check if bronze, silver, gold and metadata buckets exist (assuming they are already created)"""
        try:
            buckets = [self.bronze_bucket, self.silver_bucket, self.gold_bucket, self.metadata_bucket]
            for bucket in buckets:
                if self.client.bucket_exists(bucket):
                    logger.info(f"📁 Bucket exists: {bucket}")
                else:
                    logger.warning(f"⚠️ Bucket not found: {bucket}")
                    return False
            return True
        except S3Error as e:
            logger.error(f"❌ Failed to check buckets: {e}")
            return False
    
    def upload_raw_csv_with_custom_name(self, file_path: Path, data_type: str, custom_filename: str, period: str = None) -> bool:
        """Upload raw CSV file to Bronze layer with custom filename"""
        try:
            if not period:
                # Extract period from filename
                period = self._extract_period_from_filename(file_path.name)
            
            # Object path: period/custom_filename (no bronze prefix)
            if data_type and data_type.strip():
                object_name = f"{period}/{custom_filename}"  # Removed subdir data_type for simplicity
            else:
                object_name = f"{period}/{custom_filename}"
            
            self.client.fput_object(
                bucket_name=self.bronze_bucket,
                object_name=object_name,
                file_path=str(file_path)
            )
            
            logger.info(f"✅ Uploaded {file_path.name} to {object_name}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to upload {file_path}: {e}")
            return False
    
    def list_bronze_files(self, period: str = None) -> dict:
        """List all files in Bronze layer"""
        try:
            prefix = f"{period}/" if period else ""
            objects = self.client.list_objects(self.bronze_bucket, prefix=prefix, recursive=True)
            
            files_by_period = {}
            for obj in objects:
                # Parse path: period/filename
                path_parts = obj.object_name.split('/')
                if len(path_parts) >= 2:
                    period_name = path_parts[0]
                    filename = '/'.join(path_parts[1:])  # Handle if subdirs
                    if period_name not in files_by_period:
                        files_by_period[period_name] = []
                    files_by_period[period_name].append(filename)
            
            return files_by_period
            
        except Exception as e:
            logger.error(f"❌ Failed to list bronze files: {e}")
            return {}
    
    def _extract_period_from_filename(self, filename: str) -> str:
        """Extract period from filename"""
        # Example: EtsyDeposits2025-1.csv -> 2025-01
        match = re.search(r'(\d{4})-(\d{1,2})', filename)
        if match:
            year = match.group(1)
            month = match.group(2).zfill(2)
            return f"{year}-{month}"
        return "unknown"  # Default if no match
    
    def read_bronze_csv(self, filename: str, period: str) -> pd.DataFrame:
        """Read CSV file from Bronze layer with encoding handling"""
        try:
            # Object path: period/filename
            object_name = f"{period}/{filename}"
            
            # Download from MinIO
            response = self.client.get_object(self.bronze_bucket, object_name)
            csv_data = response.read()
            
            # Try different encodings
            encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252']
            for encoding in encodings:
                try:
                    df = pd.read_csv(io.BytesIO(csv_data), encoding=encoding)
                    logger.info(f"✅ Read {len(df)} rows from {object_name}, encoding: {encoding}")
                    return df
                except UnicodeDecodeError:
                    continue
            
            # Fallback
            df = pd.read_csv(io.BytesIO(csv_data), encoding='utf-8', errors='ignore')
            logger.warning(f"⚠️ Read with errors ignored: {object_name}")
            return df
            
        except Exception as e:
            logger.error(f"❌ Failed to read bronze file {filename}: {e}")
            return None
        finally:
            if 'response' in locals():
                response.close()
                response.release_conn()
    
    def upload_silver_parquet(self, df: pd.DataFrame, filename: str, period: str) -> bool:
        """Upload cleaned DataFrame to Silver bucket as Parquet with explicit schema"""
        try:
            # Try to use dataset-specific schema; fallback to inferred
            data_type_guess = filename.replace('etsy_', '').replace('.parquet', '')
            try:
                schema = get_schema_for_dataframe(data_type_guess, df)
            except Exception:
                schema = infer_pyarrow_schema(df)

            # Convert DataFrame to Parquet bytes with schema
            table = pa.Table.from_pandas(df, schema=schema, preserve_index=False)
            parquet_buffer = io.BytesIO()
            pq.write_table(table, parquet_buffer)
            parquet_buffer.seek(0)
            
            # Object path: period/filename
            object_name = f"{period}/{filename}"
            
            # Upload to MinIO Silver bucket
            self.client.put_object(
                bucket_name=self.silver_bucket,
                object_name=object_name,
                data=parquet_buffer,
                length=parquet_buffer.getbuffer().nbytes,
                content_type='application/octet-stream'
            )
            
            logger.info(f"✅ Uploaded cleaned data to {object_name} (Parquet)")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to upload to silver {filename}: {e}")
            return False
    
    def list_silver_files(self, period: str = None) -> dict:
        """List all files in Silver bucket"""
        try:
            prefix = f"{period}/" if period else ""
            objects = self.client.list_objects(self.silver_bucket, prefix=prefix, recursive=True)
            
            files_by_period = {}
            for obj in objects:
                # Parse path: period/filename
                path_parts = obj.object_name.split('/')
                if len(path_parts) >= 2:
                    period_name = path_parts[0]
                    filename = '/'.join(path_parts[1:])  # Handle subdirs
                    if period_name not in files_by_period:
                        files_by_period[period_name] = []
                    files_by_period[period_name].append(filename)
            
            return files_by_period
            
        except Exception as e:
            logger.error(f"❌ Failed to list silver files: {e}")
            return {}

    def list_gold_files(self) -> dict:
        """List all files in Gold bucket with period structure"""
        try:
            objects = self.client.list_objects(self.gold_bucket, recursive=True)

            files_by_period = {}
            for obj in objects:
                # Parse path: period/filename (e.g., "2025-01/data.parquet")
                path_parts = obj.object_name.split('/')
                if len(path_parts) >= 2:
                    period = path_parts[0]
                    filename = '/'.join(path_parts[1:])  # filename
                    if period not in files_by_period:
                        files_by_period[period] = []
                    files_by_period[period].append(filename)

            return files_by_period

        except Exception as e:
            logger.error(f"❌ Failed to list gold files: {e}")
            return {}

    def read_silver_parquet(self, filename: str, period: str) -> pd.DataFrame:
        """Read Parquet file from Silver layer"""
        try:
            # Object path: period/filename
            object_name = f"{period}/{filename}"
            
            # Download from MinIO
            response = self.client.get_object(self.silver_bucket, object_name)
            parquet_data = response.read()
            
            # Convert to DataFrame
            parquet_buffer = io.BytesIO(parquet_data)
            table = pq.read_table(parquet_buffer)
            df = table.to_pandas()
            
            logger.info(f"✅ Read {filename} from Silver layer (Parquet)")
            return df
            
        except Exception as e:
            logger.error(f"❌ Failed to read {filename} from Silver: {e}")
            return pd.DataFrame()
        finally:
            if 'response' in locals():
                response.close()
                response.release_conn()

    def save_partitioned_parquet(self, df: pd.DataFrame, bucket: str, prefix: str, partition_cols: list = None) -> bool:
        """Save DataFrame as Parquet files to MinIO Gold layer with Silver-like structure"""
        try:
            # Default to current period if no partition specified
            if partition_cols is None:
                # Use current date period like silver layer
                current_date = pd.Timestamp.now()
                period = f"{current_date.year:04d}-{current_date.month:02d}"

                # Save as single file with period structure like silver
                parquet_buffer = io.BytesIO()
                df.to_parquet(parquet_buffer, index=False, compression='snappy')
                parquet_buffer.seek(0)

                object_name = f"{prefix}/{period}/data.parquet" if prefix else f"{period}/data.parquet"
                self.client.put_object(
                    bucket_name=bucket,
                    object_name=object_name,
                    data=parquet_buffer,
                    length=parquet_buffer.getbuffer().nbytes,
                    content_type='application/octet-stream'
                )

                logger.info(f"✅ Saved parquet to {bucket}/{object_name}")
                return True

            # If partition columns specified, use time-based partitioning
            # Ensure partition columns exist
            for col in partition_cols:
                if col not in df.columns:
                    logger.warning(f"⚠️ Partition column '{col}' not found in DataFrame")
                    if col == 'year' and 'date' in df.columns:
                        df[col] = pd.to_datetime(df['date']).dt.year
                    elif col == 'month' and 'date' in df.columns:
                        df[col] = pd.to_datetime(df['date']).dt.month

            # Group by partition columns and save each partition
            if partition_cols:
                grouped = df.groupby(partition_cols)
                for partition_values, group_df in grouped:
                    # Create period-like path from partition values
                    try:
                        if isinstance(partition_values, tuple):
                            # Handle multiple partition columns
                            if len(partition_values) >= 2:
                                year, month = partition_values[0], partition_values[1]
                                # Safe conversion to int
                                year_int = int(year) if year is not None else 2025
                                month_int = int(month) if month is not None else 1
                                period_base = f"{year_int:04d}-{month_int:02d}"
                                
                                # Add additional partition values as path segments
                                if len(partition_values) > 2:
                                    additional_parts = []
                                    for part in partition_values[2:]:
                                        # Clean and sanitize each part for filesystem
                                        clean_part = str(part).replace('/', '-').replace('\\', '-').replace(' ', '_')
                                        additional_parts.append(clean_part)
                                    period_path = period_base + "/" + "/".join(additional_parts)
                                else:
                                    period_path = period_base
                            else:
                                # Single value in tuple
                                single_val = partition_values[0]
                                try:
                                    year_int = int(single_val)
                                    period_path = f"{year_int:04d}"
                                except (ValueError, TypeError):
                                    period_path = str(single_val).replace('/', '-').replace('\\', '-').replace(' ', '_')
                        else:
                            # Single partition column - safe conversion
                            if partition_values is not None:
                                try:
                                    # Try to convert to int (assume year)
                                    year_int = int(partition_values)
                                    period_path = f"{year_int:04d}"
                                except (ValueError, TypeError):
                                    # If not a number, use as string
                                    period_path = str(partition_values).replace('/', '-').replace('\\', '-').replace(' ', '_')
                            else:
                                period_path = "unknown"
                    except Exception as e:
                        logger.warning(f"Error creating partition path: {e}")
                        period_path = "unknown"

                    # Convert to parquet bytes
                    parquet_buffer = io.BytesIO()
                    group_df.to_parquet(parquet_buffer, index=False, compression='snappy')
                    parquet_buffer.seek(0)

                    # Upload to MinIO with period structure like silver
                    object_name = f"{prefix}/{period_path}/data.parquet" if prefix else f"{period_path}/data.parquet"
                    self.client.put_object(
                        bucket_name=bucket,
                        object_name=object_name,
                        data=parquet_buffer,
                        length=parquet_buffer.getbuffer().nbytes,
                        content_type='application/octet-stream'
                    )

                    logger.info(f"✅ Saved partition {period_path} to {bucket}/{object_name}")

            return True

        except Exception as e:
            logger.error(f"❌ Failed to save partitioned parquet: {e}")
            return False

    def save_text(self, text: str, bucket: str, object_name: str) -> bool:
        """Save text content to MinIO"""
        try:
            # Convert text to bytes
            text_bytes = text.encode('utf-8')
            text_buffer = io.BytesIO(text_bytes)

            # Upload to MinIO
            self.client.put_object(
                bucket_name=bucket,
                object_name=object_name,
                data=text_buffer,
                length=len(text_bytes),
                content_type='text/plain'
            )

            logger.info(f"✅ Saved text to {bucket}/{object_name}")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to save text: {e}")
            return False

    def show_layer_structure(self) -> None:
        """Show structure of all data layers (Bronze, Silver, Gold)"""
        logger.info("📊 DATA LAKE STRUCTURE OVERVIEW")
        logger.info("=" * 60)

        try:
            # Bronze Layer
            logger.info("\n🏗️  BRONZE LAYER (Raw Data)")
            logger.info("-" * 30)
            bronze_files = self.list_bronze_files()
            if bronze_files:
                for period, files in bronze_files.items():
                    logger.info(f"📁 {period}/")
                    for file in files:
                        logger.info(f"  📄 {file}")
            else:
                logger.info("  (No files found)")

            # Silver Layer
            logger.info("\n✨ SILVER LAYER (Cleaned Data)")
            logger.info("-" * 30)
            silver_files = self.list_silver_files()
            if silver_files:
                for period, files in silver_files.items():
                    logger.info(f"📁 {period}/")
                    for file in files:
                        logger.info(f"  📄 {file}")
            else:
                logger.info("  (No files found)")

            # Gold Layer
            logger.info("\n🥇 GOLD LAYER (Analytics Data)")
            logger.info("-" * 30)
            gold_files = self.list_gold_files()
            if gold_files:
                for period, files in gold_files.items():
                    logger.info(f"📁 {period}/")
                    for file in files:
                        logger.info(f"  📄 {file}")
            else:
                logger.info("  (No files found)")

        except Exception as e:
            logger.error(f"❌ Failed to show layer structure: {e}")


def get_minio_client() -> MinIOClient:
    """Get MinIO client instance"""
    return MinIOClient()


if __name__ == "__main__":
    # Show data lake structure overview
    client = get_minio_client()
    client.show_layer_structure()