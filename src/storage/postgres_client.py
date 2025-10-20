"""
PostgreSQL client for loading star schema data to database
"""

import pandas as pd
import psycopg2
from sqlalchemy import create_engine, text
import logging
import os
from dotenv import load_dotenv
from pathlib import Path
import io
from typing import Dict, Any, Optional

# Load environment variables from .env file
load_dotenv()

logger = logging.getLogger(__name__)

class PostgreSQLClient:
    """PostgreSQL client for loading star schema data"""
    
    def __init__(self):
        # Load PostgreSQL configuration from .env file
        self.config = {
            'host': os.getenv('POSTGRES_HOST', 'localhost'),
            'port': int(os.getenv('POSTGRES_PORT', '5432')),
            'database': os.getenv('POSTGRES_DB', 'etsy'),
            'user': os.getenv('POSTGRES_USER', 'etsy'),
            'password': os.getenv('POSTGRES_PASSWORD', 'etsy')
        }
        
        logger.info(f"📋 PostgreSQL config loaded: {self.config['host']}:{self.config['port']}/{self.config['database']}")
        
        self.engine = None
        self.connection = None
        
    def connect(self) -> bool:
        """Connect to PostgreSQL database"""
        try:
            # Create SQLAlchemy engine
            connection_string = (
                f"postgresql://{self.config['user']}:{self.config['password']}"
                f"@{self.config['host']}:{self.config['port']}/{self.config['database']}"
            )
            
            self.engine = create_engine(connection_string)
            
            # Test connection
            with self.engine.connect() as conn:
                result = conn.execute(text("SELECT 1"))
                result.fetchone()
                
            logger.info(f"✅ Connected to PostgreSQL: {self.config['database']}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to connect to PostgreSQL: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from database"""
        if self.engine:
            self.engine.dispose()
            logger.info("🔌 Disconnected from PostgreSQL")
    
    def check_tables_exist(self, table_names: list) -> Dict[str, bool]:
        """Check if tables exist in database"""
        try:
            with self.engine.connect() as conn:
                existing_tables = {}
                for table_name in table_names:
                    result = conn.execute(text("""
                        SELECT EXISTS (
                            SELECT FROM information_schema.tables 
                            WHERE table_name = :table_name
                        )
                    """), {"table_name": table_name})
                    exists = result.fetchone()[0]
                    existing_tables[table_name] = exists
                    logger.info(f"📋 Table {table_name}: {'✅ exists' if exists else '❌ missing'}")
                
                return existing_tables
                
        except Exception as e:
            logger.error(f"❌ Failed to check tables: {e}")
            return {table_name: False for table_name in table_names}
    
    def load_dataframe_to_table(self, df: pd.DataFrame, table_name: str, 
                               if_exists: str = 'append', chunk_size: int = 1000) -> bool:
        """Load DataFrame to PostgreSQL table"""
        try:
            if df.empty:
                logger.warning(f"⚠️ DataFrame for {table_name} is empty, skipping")
                return True
            
            logger.info(f"📤 Loading {len(df)} rows to {table_name}...")
            
            # Convert numpy arrays to Python lists for PostgreSQL compatibility
            df_clean = self._convert_numpy_arrays(df)
            
            # Load data in chunks to avoid memory issues
            # For dim_time, only insert if table is empty to avoid duplicate key errors
            if table_name == 'dim_time':
                # Check if dim_time table is empty
                with self.engine.connect() as conn:
                    result = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
                    count = result.fetchone()[0]
                
                if count > 0:
                    logger.info(f"⏭️ Skipping load for {table_name} (already has {count} rows)")
                    return True
                else:
                    table_if_exists = 'append'
            else:
                table_if_exists = if_exists
            
            df_clean.to_sql(
                name=table_name,
                con=self.engine,
                if_exists=table_if_exists,
                index=False,
                chunksize=chunk_size,
                method='multi'
            )
            
            logger.info(f"✅ Successfully loaded {len(df)} rows to {table_name}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to load data to {table_name}: {e}")
            import traceback
            logger.error(f"❌ Full error: {traceback.format_exc()}")
            return False
    
    def load_star_schema(self, star_schema: Dict[str, pd.DataFrame], 
                        if_exists: str = 'append', clear_existing: bool = False) -> Dict[str, bool]:
        """Load complete star schema to PostgreSQL"""
        if not self.engine:
            logger.error("❌ Not connected to PostgreSQL")
            return {table_name: False for table_name in star_schema.keys()}
        
        results = {}
        
        # Check if tables exist
        table_names = list(star_schema.keys())
        existing_tables = self.check_tables_exist(table_names)
        
        # Clear existing data if requested
        if clear_existing:
            logger.info("🗑️ Clearing existing data from tables...")
            
            # Clear fact tables first (to avoid foreign key violations)
            fact_tables = [name for name in table_names if name.startswith('fact_')]
            dimension_tables = [name for name in table_names if name.startswith('dim_')]
            
            # Clear fact tables first
            for table_name in fact_tables:
                if existing_tables.get(table_name, False):
                    try:
                        with self.engine.connect() as conn:
                            conn.execute(text(f"DELETE FROM {table_name}"))
                            conn.commit()
                        
                        logger.info(f"✅ Cleared data from {table_name}")
                    except Exception as e:
                        logger.error(f"❌ Failed to clear {table_name}: {e}")
            
            # Clear dimension tables after fact tables (skip dim_time as it's static)
            for table_name in dimension_tables:
                if existing_tables.get(table_name, False):
                    # Skip dim_time as it's static data that doesn't need to be refreshed
                    if table_name == 'dim_time':
                        logger.info(f"⏭️ Skipping clear for {table_name} (static data)")
                        continue
                        
                    try:
                        with self.engine.connect() as conn:
                            conn.execute(text(f"DELETE FROM {table_name}"))
                            conn.commit()
                        
                        logger.info(f"✅ Cleared data from {table_name}")
                    except Exception as e:
                        logger.error(f"❌ Failed to clear {table_name}: {e}")
                        import traceback
                        logger.error(f"❌ Clear error details: {traceback.format_exc()}")
        
        # Load dimension tables first (for referential integrity)
        dimension_tables = [name for name in table_names if name.startswith('dim_')]
        fact_tables = [name for name in table_names if name.startswith('fact_')]
        
        # Load dimensions first
        logger.info("📊 Loading dimension tables...")
        for table_name in sorted(dimension_tables):
            if table_name in star_schema:
                df = star_schema[table_name]
                success = self.load_dataframe_to_table(df, table_name, if_exists)
                results[table_name] = success
                if not success:
                    logger.error(f"❌ FAILED to load dimension table: {table_name}")
        
        # Load fact tables
        logger.info("📈 Loading fact tables...")
        for table_name in sorted(fact_tables):
            if table_name in star_schema:
                df = star_schema[table_name]
                success = self.load_dataframe_to_table(df, table_name, if_exists)
                results[table_name] = success
                if not success:
                    logger.error(f"❌ FAILED to load fact table: {table_name}")
        
        # Summary
        successful = sum(1 for success in results.values() if success)
        total = len(results)
        logger.info(f"📋 Load Summary: {successful}/{total} tables loaded successfully")
        
        return results

    def _convert_numpy_arrays(self, df: pd.DataFrame) -> pd.DataFrame:
        """Convert numpy arrays to Python lists for PostgreSQL compatibility"""
        df_clean = df.copy()
        
        for col in df_clean.columns:
            # Check if column contains numpy arrays
            if df_clean[col].dtype == 'object':
                # Apply conversion to each cell
                def convert_cell(x):
                    # Handle numpy arrays first to avoid pd.isna() issues
                    if hasattr(x, 'tolist') and hasattr(x, 'shape'):  # numpy array
                        if x.size == 0:
                            return None
                        return x.tolist()
                    elif isinstance(x, (list, tuple)):
                        if len(x) == 0:
                            return None
                        return list(x)
                    elif pd.isna(x):
                        return None
                    else:
                        return x
                
                df_clean[col] = df_clean[col].apply(convert_cell)
        
        return df_clean

    def get_table_row_count(self, table_name: str) -> int:
        """Get row count for a table"""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
                count = result.fetchone()[0]
                return count
        except Exception as e:
            logger.error(f"❌ Failed to get row count for {table_name}: {e}")
            return 0
    
    def get_database_summary(self) -> Dict[str, int]:
        """Get summary of all tables in database"""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text("""
                    SELECT table_name, 
                           (xpath('/row/c/text()', query_to_xml(format('select count(*) as c from %I.%I', 
                                                                      table_schema, table_name), false, true, '')))[1]::text::int AS row_count
                    FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                """))
                
                summary = {}
                for row in result:
                    table_name = row[0]
                    row_count = row[1] if row[1] is not None else 0
                    summary[table_name] = row_count
                    logger.info(f"📊 {table_name}: {row_count:,} rows")
                
                return summary
                
        except Exception as e:
            logger.error(f"❌ Failed to get database summary: {e}")
            return {}
    
    def validate_data_integrity(self, star_schema: Dict[str, pd.DataFrame]) -> bool:
        """Validate data integrity after loading"""
        logger.info("🔍 Validating data integrity...")
        
        try:
            # Check if all tables have data
            for table_name, df in star_schema.items():
                if not df.empty:
                    db_count = self.get_table_row_count(table_name)
                    expected_count = len(df)
                    
                    if db_count != expected_count:
                        logger.warning(f"⚠️ {table_name}: Expected {expected_count}, got {db_count}")
                        return False
                    else:
                        logger.info(f"✅ {table_name}: {db_count} rows match expected")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Data integrity validation failed: {e}")
            return False


def get_postgres_client() -> PostgreSQLClient:
    """Get PostgreSQL client instance"""
    return PostgreSQLClient()


if __name__ == "__main__":
    # Test connection and show database summary
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    
    client = get_postgres_client()
    if client.connect():
        client.get_database_summary()
        client.disconnect()
