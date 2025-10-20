#!/usr/bin/env python3
"""
CREATE POSTGRES TABLES ONLY
Chỉ tạo schema mà không load data
"""

import psycopg2
import logging
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv('config.env')
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_tables():
    """Create PostgreSQL tables from SQL file"""
    
    # PostgreSQL config
    postgres_config = {
        'host': 'localhost',
        'port': '5432', 
        'database': os.getenv('POSTGRES_DB', 'etsy'),
        'user': os.getenv('POSTGRES_USER', 'etsy'),
        'password': os.getenv('POSTGRES_PASSWORD', 'etsy')
    }
    
    # Read SQL file
    sql_file = Path('infrastructure/postgres/schema.sql')
    if not sql_file.exists():
        logger.error("❌ infrastructure/postgres/schema.sql not found")
        return False
    
    try:
        # Connect to PostgreSQL
        logger.info("🔗 Connecting to PostgreSQL...")
        conn = psycopg2.connect(**postgres_config)
        cursor = conn.cursor()
        
        # Read and execute SQL
        logger.info("📋 Creating tables...")
        sql_content = sql_file.read_text(encoding='utf-8')
        cursor.execute(sql_content)
        
        # Commit changes
        conn.commit()
        cursor.close()
        conn.close()
        
        logger.info("Tables created successfully!")
        return True
        
    except Exception as e:
        logger.error(f"Error creating tables: {e}")
        return False

if __name__ == "__main__":
    if create_tables():
        print("PostgreSQL tables created!")
    else:
        print("Failed to create tables!")
